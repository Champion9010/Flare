import base64
import json

from flare.gallery import Gallery, decode
from tests.test_server_api import api  # noqa: F401  (the local server, as a fixture)

PNG = b"\x89PNG\r\n\x1a\n" + b"\0" * 64
JPG = b"\xff\xd8\xff\xe0" + b"\0" * 64


def url(raw, kind="png"):
    return f"data:image/{kind};base64," + base64.b64encode(raw).decode()


def test_only_pictures_are_kept():
    assert decode(url(PNG))[1] == "png" and decode(url(JPG, "jpeg"))[1] == "jpg"
    assert decode(url(b"RIFF\0\0\0\0WEBPVP8 "))[1] == "webp"
    assert decode(url(b"<svg onload=alert(1)>"))[0] is None           # not a JPG/PNG/WebP
    assert decode(url(b"RIFF\0\0\0\0WAVEfmt "))[0] is None             # RIFF, but not WebP
    assert decode("")[0] is None and decode(None)[0] is None


def test_screenshots_add_update_delete(tmp_path):
    g = Gallery(tmp_path)
    a = g.add(url(PNG), flight_id=7, caption="  Sunset  ")["shot"]
    b = g.add(url(JPG, "jpeg"))["shot"]
    assert a["caption"] == "Sunset" and a["flight_id"] == 7 and b["flight_id"] is None
    assert {s["id"] for s in g.list()} == {a["id"], b["id"]}
    b2 = g.update(b["id"], {"top": True, "flight_id": "7", "caption": "x" * 500})["shot"]
    assert b2["top"] is True and b2["flight_id"] == 7 and len(b2["caption"]) == 200
    assert g.shot_file(a["id"])[1] == "image/png" and g.shot_file(b["id"])[0].read_bytes() == JPG
    g.forget_flight(7)
    assert all(s["flight_id"] is None for s in g.list())
    assert g.delete(a["id"]) and not g.delete(a["id"]) and g.shot_file(a["id"]) is None
    assert not (tmp_path / "gallery" / a["file"]).exists()
    assert "error" in g.add(url(b"not a picture")) and "error" in g.update("nope", {})


def test_background_and_picture(tmp_path):
    g = Gallery(tmp_path)
    assert g.info()["background"] is None
    v1 = g.set_image("background", url(PNG))["background"]
    first = g.image_file("background")[0]
    v2 = g.set_image("background", url(JPG, "jpeg"))["background"]
    assert v1 != v2 and not first.exists() and g.image_file("background")[1] == "image/jpeg"   # the old file goes
    shot = g.add(url(PNG))["shot"]
    assert g.use_shot("avatar", shot["id"])["avatar"] and g.image_file("avatar")[1] == "image/png"
    g.set_image("background", None)
    assert g.image_file("background") is None and g.info()["background"] is None and g.info()["avatar"]
    assert "error" in g.set_image("other", url(PNG)) and "error" in g.use_shot("avatar", "nope")




def test_profile_endpoints(api):  # noqa: F811  (the fixture imported above)
    call, app, lb = api
    code, _, body = call("/api/gallery", "POST", {"data": url(PNG), "caption": "Hi"})
    shot = json.loads(body)["shot"]
    assert code == 200 and call("/api/gallery", "POST", {"data": url(b"nope")}, flare=False)[0] == 403
    assert call("/api/gallery", "POST", {"data": url(b"nope")})[0] == 400
    info = json.loads(call("/api/gallery")[2])
    assert [s["id"] for s in info["shots"]] == [shot["id"]]
    code, ctype, raw = call(f"/api/gallery/{shot['id']}")
    assert code == 200 and ctype == "image/png" and raw == PNG
    assert json.loads(call(f"/api/gallery/{shot['id']}", "POST", {"top": True})[2])["shot"]["top"] is True
    assert call("/api/profile/background", "POST", {"shot": shot["id"]})[0] == 200
    v = json.loads(call("/api/gallery")[2])["background"]
    assert v and call(f"/api/profile/background?v={v}")[2] == PNG
    assert call("/api/profile/background", "POST", {"data": None})[0] == 200 and call("/api/profile/background")[0] == 404
    assert call("/api/profile/nope", "POST", {"data": url(PNG)})[0] == 404
    assert call(f"/api/gallery/{shot['id']}", "DELETE")[0] == 200 and call(f"/api/gallery/{shot['id']}")[0] == 404
    json.loads(call("/api/settings", "POST", {"bio": " x" * 400, "pilot_name": "  Champion   GCI  extra long name "})[2])
    st = app.settings
    assert len(st.get("bio")) == 300 and st.get("pilot_name") == "Champion GCI extra l"
