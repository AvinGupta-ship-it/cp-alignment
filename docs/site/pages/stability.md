# API stability

From version 1.0.0 the public API of `cpalloc`, `cpflex` and `dcatlas` is every name listed in
the `__all__` of any of their modules. The list is recorded in `docs/public_api.txt` and a test
fails if any recorded name disappears.

- Removing or incompatibly changing a recorded name requires version 2.0.0.
- New names may be added in minor versions.
- A name to be removed is deprecated with a warning for at least one minor release first.
- Rule and instrument specification schemas follow the same policy: new optional fields may be
  added; existing fields keep their meaning.

`tools/public_api.py --write` regenerates the list when names are added.
