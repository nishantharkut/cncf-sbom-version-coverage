import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "src"))
import analyze, gomajor, parse

def test_split_purl_keeps_namespace_and_unescapes():
    assert parse.split_purl("pkg:golang/github.com/a/b@v1.2.3") == ("golang", "github.com/a/b", "v1.2.3")
    assert parse.split_purl("pkg:npm/%40scope/pkg@1.0.0?x=y") == ("npm", "@scope/pkg", "1.0.0")
    assert parse.split_purl("pkg:maven/org.x/y") == ("maven", "org.x/y", "")

def test_split_major_handles_path_and_gopkg_styles():
    assert gomajor.split_major("github.com/a/b") == ("github.com/a/b", 1, "path")
    assert gomajor.split_major("github.com/a/b/v4") == ("github.com/a/b", 4, "path")
    assert gomajor.split_major("gopkg.in/yaml.v2") == ("gopkg.in/yaml", 2, "gopkg")
    assert gomajor.module_for("gopkg.in/yaml", 3, "gopkg") == "gopkg.in/yaml.v3"

def test_proxy_escaping_of_capitals():
    assert gomajor.escape("github.com/BurntSushi/toml") == "github.com/!burnt!sushi/toml"

def test_pseudo_version_forms():
    for v in ["v0.0.0-20240101000000-abcdefabcdef", "v1.2.4-0.20240101000000-abcdefabcdef", "v2.0.0-rc.1.0.20240101000000-abcdefabcdef"]:
        assert analyze.PSEUDO.search(v)
    assert not analyze.PSEUDO.search("v1.2.3")

def test_newer_major_regex_counts_only_clean_releases():
    import re
    pattern = r'"version":\s*"v%d\.\d+\.\d+"' % 2
    assert re.search(pattern, '{"version": "v2.1.0"}')
    assert not re.search(pattern, '{"version": "v2.0.0-alpha.1"}')
    assert not re.search(pattern, '{"version": "v2.0.0-20240101000000-abcdefabcdef"}')
