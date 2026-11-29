"""Create a temporary Flutter package containing exact standalone sources/tests.
No generated bridge, native engine, custom SDK patch, or mock production widgets.
The full app and other tests are retained in the integration workflow.
"""
import pathlib
import shutil
import sys

FILES = (
    "lib/desktop/widgets/remote_brand.dart",
    "lib/desktop/widgets/remote_quick_actions.dart",
    "lib/models/remote_retry.dart",
    "lib/common/formatter/id_formatter.dart",
    "test/remote_brand_test.dart",
    "test/remote_quick_actions_test.dart",
    "test/remote_retry_test.dart",
    "test/id_formatter_test.dart",
)
PUBSPEC = """name: flutter_hbb
publish_to: none
environment:
  sdk: '^3.1.0'
dependencies:
  flutter:
    sdk: flutter
dev_dependencies:
  flutter_test:
    sdk: flutter
flutter:
  uses-material-design: true
"""

def main(dest):
    source = pathlib.Path(__file__).resolve().parents[2] / "flutter"
    dest = pathlib.Path(dest).resolve()
    dest.mkdir(parents=True, exist_ok=False)
    for name in FILES:
        target = dest / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source / name, target)
        if target.read_bytes() != (source / name).read_bytes():
            raise RuntimeError("standalone source mismatch")
    (dest / "pubspec.yaml").write_text(PUBSPEC, encoding="utf-8")
    print("Copied", len(FILES), "exact source/test files")

if __name__ == "__main__":
    main(sys.argv[1])
