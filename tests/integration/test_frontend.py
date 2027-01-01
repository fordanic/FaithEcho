from importlib.resources import files


def test_preview_is_available_in_the_installed_package() -> None:
    static = files("faithecho") / "static"
    page = (static / "index.html").read_text(encoding="utf-8")

    assert "<title>FaithEcho</title>" in page
    assert 'href="style.css"' in page
    assert (static / "style.css").is_file()
