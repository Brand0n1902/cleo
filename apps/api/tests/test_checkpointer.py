from cleo.infrastructure.checkpointer import psycopg_url


def test_psycopg_url_drops_the_sqlalchemy_driver() -> None:
    url = "postgresql+psycopg://cleo:secret@localhost:55432/cleo"

    assert psycopg_url(url) == "postgresql://cleo:secret@localhost:55432/cleo"


def test_psycopg_url_keeps_a_plain_url() -> None:
    url = "postgresql://cleo:secret@db:5432/cleo"

    assert psycopg_url(url) == url
