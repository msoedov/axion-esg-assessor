import pytest
from inline_snapshot import snapshot

from axion.objectives import parse_objectives

MD = """# Title
intro
## Objectives
### 1. First thing
- **Met when:** a
### 12. Second
body
## Definitions
- defs
"""


@pytest.mark.parametrize(
    "markdown, expected",
    [
        (MD, snapshot([(1, 'First thing', """\
### 1. First thing
- **Met when:** a\
"""), (12, 'Second', """\
### 12. Second
body\
""")])),
        ("# nothing here\n## Objectives\n", snapshot([])),
        ("### 7. Only one\ntext", snapshot([(7, 'Only one', """\
### 7. Only one
text\
""")])),
    ],
)
def test_parse_objectives(markdown, expected):
    assert [(o.no, o.title, o.text) for o in parse_objectives(markdown)] == expected
