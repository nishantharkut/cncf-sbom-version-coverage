import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "src"))
from eol import cycle, numbers, parse, status

P = {"releases": [{"name": "3.13", "isEol": False}, {"name": "3.8", "isEol": True}, {"name": "3", "isEol": True}]}


def test_numbers():
    assert numbers("v1.8.1-rc1") == [1, 8, 1]
    assert numbers("1:5.36.0-7+deb12u4") == [5, 36, 0]
    assert numbers("unknown") == [] and numbers("") == []


def test_most_specific_cycle():
    assert cycle(P, "3.13.2")["name"] == "3.13"
    assert cycle(P, "3.80.1")["name"] == "3"
    assert cycle(P, "0.308.1") is None


def test_status_never_guesses():
    assert status(P, "3.8.20")[0] == "eol"
    assert status(P, "3.13")[0] == "supported"
    assert status(P, "")[0] == "no usable version"
    assert status(P, "0.308.1")[0] == "no matching cycle"


def test_parse():
    assert parse("pkg:npm/%40angular/core@19.2.20")[:2] == ("pkg:npm/@angular/core", "19.2.20")
    assert parse("pkg:npm/%40angular/core")[:2] == ("pkg:npm/@angular/core", "")
    assert parse("pkg:deb/debian/perl-base@5.36.0-7?arch=amd64&distro=debian-12")[2]["distro"] == ["debian-12"]
