# Contributing to BlinkQA

Small, reproducible examples are especially useful. A transition that looks wrong and a similar one that should pass make a good pair.

1. Use fictional data. Do not post customer footage, tokens, personal paths or private reports in issues or pull requests.
2. Give the expected behavior, actual result, action direction and relevant timestamps. Mention capture gaps and whether you observed the problem without recording.
3. For a scanner change, add a regression test in `tests/` and explain which normal transitions could be affected. Preserve real presentation timestamps. Keep dependency versions in the script header and requirements file aligned.

Run from the repository root in an isolated Python 3.12 environment.

```sh
python -m pip install -r skills/software-testing/scripts/requirements.txt
python -m unittest discover -s tests -v
```

The tests use synthetic arrays and the committed slide, fade and rising player videos. The optional [fixture generator](examples/fixture.py) uses Pillow and PyAV. It replaces all three samples in your working copy when run directly. Do not commit unrelated changes to the encoded file.
