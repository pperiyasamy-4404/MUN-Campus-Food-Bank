"""Item photos: staff add or change them, anyone sees them on the food cards."""

from datetime import UTC, datetime
from io import BytesIO

import pytest
from PIL import Image
from sqlalchemy import select

from app.models import Category, Item, ItemPhoto, Variety
from app.problems import Problem
from app.services import photos
from tests.helpers import add, log_in, make_staff, make_student, refused_by, stop_the_clock_at

NOW = datetime(2026, 11, 8, 18, 0, tzinfo=UTC)
# The first bytes are what count, not the rest of the file.
JPEG = b"\xff\xd8\xff\xe0" + b"pretend the rest of a photo is here"
PNG = b"\x89PNG\r\n\x1a\n" + b"rest"
WEBP = b"RIFF\x00\x00\x00\x00WEBPVP8 rest"


def picture(kind: str = "PNG", size=(20, 10), **save) -> bytes:
    """A real little picture. The server redraws every photo (review X5b), so it must be one it can read."""
    out = BytesIO()
    Image.new("RGB", size, (200, 120, 40)).save(out, kind, **save)
    return out.getvalue()


REAL_JPEG, REAL_PNG = picture("JPEG"), picture("PNG")


@pytest.fixture
def oats(db) -> Item:
    item = add(db, Item(name="Oats", category_id=add(db, Category(name="Breakfast")).id))
    add(db, Variety(item_id=item.id, name="Quick oats", stock=5))
    return item


@pytest.fixture
def sam(client, db):
    stop_the_clock_at(NOW)
    sam = make_staff(db, "Sam")
    log_in(client, db, sam, NOW)
    return sam


def put_photo(client, item: Item, data: bytes, content_type: str = "image/jpeg"):
    return client.put(f"/api/items/{item.id}/photo", content=data, headers={"Content-Type": content_type})


@pytest.mark.parametrize("data, content_type", [(JPEG, "image/jpeg"), (PNG, "image/png"), (WEBP, "image/webp")])
def test_the_kind_of_picture_comes_from_its_first_bytes(data, content_type):
    assert photos.picture_type(data) == content_type
    assert photos.picture_type(b"<svg>not a photo</svg>") is None


def test_staff_add_a_photo_and_anyone_sees_it(client, db, oats, sam):
    assert put_photo(client, oats, REAL_PNG, "image/jpeg").status_code == 204

    client.cookies.clear()
    [category] = client.get("/api/food").json()["bookable"]
    url = category["items"][0]["photo_url"]
    picture = client.get(url)

    assert url == f"/api/items/{oats.id}/photo?v={int(NOW.timestamp())}"
    assert Image.open(BytesIO(picture.content)).format == "PNG"
    # The kind the bytes say, not the kind the browser said.
    assert picture.headers["content-type"] == "image/png"
    # The address changes with the photo, so a browser may keep it. Everything else is never kept.
    assert picture.headers["cache-control"] == "public, max-age=31536000, immutable"
    assert client.get("/api/food").headers["cache-control"] == "no-store"


def test_a_new_photo_replaces_the_old_one(client, db, oats, sam):
    put_photo(client, oats, REAL_JPEG)
    put_photo(client, oats, REAL_PNG)

    assert db.scalars(select(ItemPhoto.content_type).where(ItemPhoto.item_id == oats.id)).all() == ["image/png"]


@pytest.mark.parametrize(
    "data, message",
    [
        (b"<svg>a drawing that could hold a script</svg>", "Please use a JPEG, PNG or WebP photo."),
        # It starts like a JPEG, but it isn't a picture at all.
        (JPEG, "That photo couldn't be read. Please use a JPEG, PNG or WebP photo."),
        (JPEG + b"x" * photos.MOST_BYTES, "That photo is too large. Please use one that is 2 MB or smaller."),
    ],
)
def test_only_real_photos_of_2_mb_or_less(client, db, oats, sam, data, message):
    response = put_photo(client, oats, data)

    assert response.status_code == 400
    assert response.json() == {"detail": message}


def test_staff_remove_a_photo(client, db, oats, sam):
    put_photo(client, oats, REAL_JPEG)

    assert client.delete(f"/api/items/{oats.id}/photo").status_code == 204
    assert client.get(f"/api/items/{oats.id}/photo").status_code == 404
    assert client.delete(f"/api/items/{oats.id}/photo").status_code == 404


def test_only_staff_change_photos(client, db, oats):
    stop_the_clock_at(NOW)
    assert put_photo(client, oats, JPEG).status_code == 401
    log_in(client, db, make_student(db), NOW)
    assert put_photo(client, oats, JPEG).status_code == 401
    assert client.delete(f"/api/items/{oats.id}/photo").status_code == 401


def test_a_photo_for_an_item_that_does_not_exist(client, db, sam):
    response = client.put("/api/items/999999/photo", content=REAL_JPEG, headers={"Content-Type": "image/jpeg"})

    assert response.status_code == 404


def test_sample_photos_never_replace_a_chosen_one(db, oats):
    rice = add(db, Item(name="Rice", category_id=oats.category_id))
    chosen = photos.set_photo(db, rice.id, REAL_PNG, NOW).data

    added = photos.add_sample_photos(db, NOW)

    assert added == ["Oats"]
    assert db.get(ItemPhoto, oats.id).content_type == "image/jpeg"
    assert db.get(ItemPhoto, rice.id).data == chosen


def test_a_photo_loses_its_hidden_details_like_where_it_was_taken(db, oats):
    """X5b (review, 14 Nov): phone photos carry hidden details (EXIF), like the place
    they were taken. The Stock page redraws photos, which drops them, but a photo sent
    straight to the server address kept them, and photos are public. The server now
    redraws every photo too, turned the right way up first."""
    exif = Image.Exif()
    exif[0x0112] = 6  # "turn me a quarter turn": phones save photos sideways and say so here
    exif[0x8825] = {1: "N", 2: (47.0, 34.0, 12.0), 3: "W", 4: (52.0, 42.0, 30.0)}  # where it was taken
    sideways = picture("JPEG", size=(40, 20), exif=exif.tobytes())
    assert Image.open(BytesIO(sideways)).getexif()  # the details are there before

    saved = photos.set_photo(db, oats.id, sideways, NOW)

    kept = Image.open(BytesIO(saved.data))
    assert dict(kept.getexif()) == {}
    assert kept.size == (20, 40)  # turned the right way up
    assert saved.content_type == "image/jpeg"


def test_a_photo_with_far_too_many_pixels_is_refused(db, oats):
    """A small file can hold a huge picture that would need gigabytes to open."""
    out = BytesIO()
    Image.new("1", (6000, 5000)).save(out, "PNG")

    with pytest.raises(Problem, match="too large. Please use a smaller copy"):
        photos.set_photo(db, oats.id, out.getvalue(), NOW)


def test_the_database_keeps_photos_small_and_known(db, oats):
    with refused_by(db, "ck_item_photos_content_type_is_known"):
        db.add(ItemPhoto(item_id=oats.id, content_type="image/svg+xml", data=JPEG, updated_at=NOW))
    with refused_by(db, "ck_item_photos_small_enough"):
        db.add(ItemPhoto(item_id=oats.id, content_type="image/jpeg", data=b"", updated_at=NOW))


# ---------- photos kept in memory (review H1, 14 Nov) ----------


def photo_url(client) -> str:
    [category] = client.get("/api/food").json()["bookable"]
    return category["items"][0]["photo_url"]


def test_a_photo_seen_once_comes_from_memory_after(client, db, oats, sam):
    """At 5 pm every student opens the food cards. A photo read once is kept, so the
    next phones get it without the database or a place at the door."""
    put_photo(client, oats, REAL_PNG)
    url = photo_url(client)
    first = client.get(url)
    # Gone from the database behind the server's back: only memory can answer now.
    db.execute(ItemPhoto.__table__.delete())
    db.flush()

    again = client.get(url)

    assert again.status_code == 200
    assert again.content == first.content
    assert again.headers["content-type"] == "image/png"
    assert again.headers["cache-control"] == "public, max-age=31536000, immutable"
    # The same safety headers as every other answer.
    assert again.headers["x-content-type-options"] == "nosniff"
    assert "content-security-policy" in again.headers


def test_memory_only_answers_for_the_version_it_kept(client, db, oats, sam):
    """Another address (no ?v=, or another photo's ?v=) still asks the database, so a
    second server process never serves an old photo under a new address."""
    put_photo(client, oats, REAL_PNG)
    url = photo_url(client)
    client.get(url)
    db.execute(ItemPhoto.__table__.delete())
    db.flush()

    assert client.get(f"/api/items/{oats.id}/photo").status_code == 404
    assert client.get(f"/api/items/{oats.id}/photo?v=1").status_code == 404


def test_a_changed_or_removed_photo_is_forgotten(client, db, oats, sam):
    put_photo(client, oats, REAL_PNG)
    url = photo_url(client)
    client.get(url)

    put_photo(client, oats, REAL_JPEG)  # the same second, so the same address
    assert Image.open(BytesIO(client.get(photo_url(client)).content)).format == "JPEG"

    client.delete(f"/api/items/{oats.id}/photo")
    assert client.get(url).status_code == 404


def test_memory_keeps_the_newest_photos_up_to_its_size():
    memory = photos.PhotoMemory(most_bytes=10)
    memory.keep(1, "1", "image/png", b"12345")
    memory.keep(2, "1", "image/png", b"12345")
    assert memory.get(1, "1") is not None  # used: now the newest

    memory.keep(3, "1", "image/png", b"12345")  # over 10 bytes: the oldest unused goes

    assert memory.get(2, "1") is None
    assert memory.get(1, "1") == ("image/png", b"12345")
    assert memory.get(3, "1") == ("image/png", b"12345")
    # A photo bigger than all of memory is never kept.
    memory.keep(4, "1", "image/png", b"x" * 11)
    assert memory.get(4, "1") is None
