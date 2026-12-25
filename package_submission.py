"""Build a self-contained source ZIP or check it against this project folder.

Run with Python 3.12 from the project folder. No installed packages are needed.
The archive includes the data, saved evaluations and six trusted models.
Local environments and installed dependencies are intentionally excluded.
"""

import argparse
import hashlib
import io
import json
import re
import stat
import sys
import zipfile
import zlib
from pathlib import Path


ROOT = Path(__file__).resolve().parent
DEFAULT_OUTPUT = ROOT / "submission" / "AI_Network_Intrusion_Detection_System.zip"
MANIFEST = "SHA256SUMS.txt"

# These files should match the original classroom example, even after experiments.
# Allow Git to switch line endings in these small example files.
# The ZIP and its manifest always use the actual bytes, including line endings.
REFERENCE_TEXT = {
    "data/demo_heldout_sample.csv": "af440cc537b8a114b479424352d42d7cd3f807673305a7712769d3efcb6e77b9",
    "data/example_extended.csv": "b76e5d3f2932baf3e5df8eed3100561aeb659b3e9662ed9e35c5eeafb2079ce4",
    "data/example_invalid.csv": "54bd115a4aab93a7d14d17236c64b88ab6fd9bfbf944dc707311177e0a3951e9",
    "data/example_unlabeled.csv": "7eaa1bb8d3c2defc26d97ed3c20455802fde71d75e817a764177f6d15d44a622",
    "data/practice_missing_column.csv": "21921c0960af53c897cfe29084aa0fc0051dbeb5abca35226c0022b7187a9bfa",
    "data/practice_traffic.csv": "229df7ed6fe4b0cd2b992089a041f5c3bff91801b6100fdba78c10e8875dadd7",
}
# Keep the trusted bundles, evidence and training example byte-for-byte intact.
REFERENCE_BYTES = {
    "artifacts/ml_v1/compact.joblib": "92c90574665bd2f79839708e349d0767778782efa596cab7908091f8de123022",
    "artifacts/ml_v1/full.joblib": "221ec05bccd16edde2ca0f00c03c958693f644e64455c5ef074416860be19e4e",
    "data/example_ml_training.csv": "bdaa8c0b6f178d6a9e68af6e3ff51f542ac87e31aef54271c02fdb03d7cb86fa",
    "artifacts/ml_v1/scores.npz": "a7fb7a7318e5bb229fd44b3a0e370dfa6b6201d7faa3b37c853f92994f48e765",
    "data/raw/KDDTest+.txt": "fa46b0935342616aa83b7c2578db355b6a7aaabbc492248172c7a1e8b7ab8f84",
    "artifacts/ml_v1/freeze.json": "582a7eb6a2e9fe5f7fdf99a5b8178698b0e3f0e3c3e97b047ab3cb472008db5c",
    "artifacts/ml_v1/pre_evaluation.json": "e63be160e2462be20744fcadb0dd4e4f415656d57d6ea80874a75472d49d6a48",
    "artifacts/ml_v1/history.json": "8ef16ec3eb498f56f74e98af7e31dab4ff459874523749a9b3a24e3f807282bb",
    "data/raw/KDDTrain+.txt": "1b86d2f957b33082081bba410fe129b475efebcc13c9014c3f447c8271aadf95",
    "data/prepared/nsl_kdd_train.csv": "7905598e18887a900a3f2bd408deaa0fd293be512757266a19f394c2c580d460",
    "data/prepared/nsl_kdd_train_extended.csv": "0e281bd2e12afbea6651541b533b9966a66bd06865039aa78c56742f091e42f4",
    "artifacts/stage3/evaluation.json": "9dd4b45b1a301dff62ebee987117bc764765fe08695dc516b177499426284bb9",
    "artifacts/stage6/evaluation.json": "4830a9932e0b75548ccc015221095628ebf46654e8e54c7e9d6b23af57ae55ca",
    "artifacts/stage3/heldout_predictions.csv": "5e079f10f6401765a22ffa5ba9cc90dd4e24d1c6414bb769629076d657ff1c43",
    "artifacts/stage6/heldout_predictions.csv": "739e424a225dd91bf8dcc710a36ec69b1c925049e86518fdf1bf1ea216b4031b",
    "artifacts/stage3/model.joblib": "db0a6c7e227c2934fb464b0f608ac06ab81c82dc9f9ace5013953b45410d3ff7",
    "artifacts/stage6/dt_extended.joblib": "51c01c530ccffd882708285600dbe957aa00b24f247803bbd31021a8f6ba43da",
    "artifacts/stage6/rf_3features.joblib": "8b5d0b2488876b91c6d0617c95dd5dd344d645f83262b9103ca09f16153b2091",
    "artifacts/stage6/rf_extended.joblib": "f4be4f2865e2941601f5015a1e7147f6699059f687bc2cc4418ed07f62778b8f",
}

# Add new source files here after reviewing them. Never collect whole folders
# automatically, since they can contain uploads, credentials or local test output.
SOURCE_FILES = {
    "": """
        .gitattributes .gitignore README.md requirements.txt start_dashboard.cmd
        radar_live.py radar_game.py radar_data.py radar_checks.py radar_train.py
        radar_evaluate.py radar_features.py radar_replay.py radar_split.py
        check_csv.py explain_tree.py export_overview_data.py
        make_demo_data.py model_catalog.py package_submission.py pipeline_files.py
        predict_csv.py prepare_data.py prepare_extended.py serve_dashboard.py
        train_compare.py train_model.py validation_sensitivity.py
        verify_overview_data.py verify_stage3.py verify_stage6.py
        ml_features.py ml_history.py ml_metrics.py ml_train.py ml_freeze.py
        ml_evaluate.py ml_reference.py ml_examples.py ml_export.py requirements-ml.txt
        export_ml_catalog.py verify_ml.py MODEL_COMPARISON.csv
        live_features.py live_train.py live_capture.py live_detector.py live_records.py
        live_test_attacks.py live_decision.py requirements-live.txt start_live_demo.cmd
    """,
    "artifacts/ml_v1/": """
        features.json plan.json trials.json validation.npz evaluation.json
    """,
    "tests/": """
        test_radar_game.py test_radar_live.py test_live_features.py test_live_capture.py
        test_live_detector.py test_live_attacks.py test_live_api.py test_live_decision.py
        test_start_live.py
        test_api.py test_explain.py test_packaging.py test_prediction.py test_preparation.py
        test_ml_protocol.py test_ml_inference.py test_ml_history.py test_verify_ml.py
    """,
    "documentation/": """
        README.md DEMO_SCRIPT.md GROUP_RESPONSIBILITIES.md INSTALLATION_GUIDE.md PRESENTATION_GUIDE.md PROJECT_REPORT.md
        SYSTEM_ARCHITECTURE.md TEST_SUMMARY.md VIVA_GUIDE.md VIVA_ONE_PAGE.md NIDS_Final.pptx
        RADAR_DATA.md RADAR_DEMO.md
    """,
    "frontend/": """
        .gitignore README.md index.html package.json package-lock.json
        playwright.config.js vite.config.js public/favicon.svg
    """,
    "frontend/src/": """
        qrSvg.js radar.css radarApi.js useGameState.js useRadarState.js
        App.jsx data/overview.json data/ml_models.json data/ml.json mlCatalog.js main.jsx about.css analyze.css cube.css dashboard.css
        stats.css styles.css alerts.js api.js architecture.js attacks.js download.js
        explainError.js fieldLayout.js fieldLayout3d.js importance.js motion.js overview.js
        stats.js useAlertsState.js useAnalyzeState.js useAttackState.js useFileComparison.js
        useOverviewState.js useWidth.js views.js live.css useLiveState.js
    """,
    "frontend/src/components/": """
        AttackRadarPage.jsx LiveMonitorPage.jsx FlowComposer.jsx PhonePlayPage.jsx SneakGamePage.jsx
        reactbits/DecryptedText.jsx reactbits/ShinyBadge.jsx reactbits/SpotlightCard.jsx
        reactbits/SquaresGrid.jsx reactbits/reactbits.css
        AboutPage.jsx AlertsPage.jsx AnalyzePage.jsx ArchitectureDiagram.jsx AttacksPage.jsx
        Breakdown.jsx BusyBar.jsx CopyCommand.jsx CountUp.jsx FallbackBoundary.jsx
        Incompatible.jsx Inspector.jsx MarkPicker.jsx Masthead.jsx OverviewPage.jsx
        PerformancePage.jsx PredictionCube.jsx PredictionField.jsx RecordExplorer.jsx
        Settings.jsx TestScores.jsx TrafficStats.jsx WhyFlagged.jsx
    """,
    "frontend/tests/": """
        analyze.test.js fieldLayout3d.test.js importance.test.js mlAnalyze.test.js motion.test.js
        stats.test.js radarGame.test.js liveMonitor.test.js
    """,
    "frontend/browser/": """
        a11y.spec.js alerts.spec.js capture.mjs cli.js demo-script.spec.js
        interaction.spec.js journey.spec.js ml-analyze.spec.js motion-check.mjs overview.spec.js
        pages.spec.js
        routes.spec.js radar-game.spec.js live.spec.js
    """,
}

# Files kept in the Git repository but deliberately left out of the student ZIP: notes from
# building the project with AI coding assistants, and the archive folder. A test
# checks that every other file in the repository is listed above, so none goes missing.
DEVELOPMENT_ONLY = {
    # Local lab recordings and derived artifacts stay on the research laptop.
    # See documentation/RADAR_DATA.md for terms and RAM-only demo scope.
    "artifacts/radar_v1/development.json", "artifacts/radar_v1/freeze.json",
    "artifacts/radar_v1/model.joblib", "artifacts/radar_v1/replay.json",
    "artifacts/radar_v1/test_results.json", "artifacts/radar_v1/test_scores.npz",
    "artifacts/radar_v1/test_started.json", "data/prepared/cicids2017/development.csv.gz",
    "data/prepared/cicids2017/replay_stream.csv",
    # Trained on the same local dataset, so the live model stays out of the ZIP too.
    "artifacts/live_v1/model.joblib", "artifacts/live_v1/results.json",
    "documentation/LIVE_DETECTOR_PLAN.md",
    # The search for a better live model. It needs the same local dataset.
    "live_search.py", "tests/test_live_search.py", "documentation/LIVE_MODEL_SEARCH.md",
    "documentation/live_model_search.json",
    # One test of the finished model on another dataset, which is not in the project.
    "live_outside_test.py", "tests/test_live_outside.py", "documentation/LIVE_OUTSIDE_TEST.md",
    "documentation/live_outside_test.json",
    # Drafts for a live version of the talk and report, and the Word copy to fill in.
    "documentation/live_drafts/PROJECT_REPORT.docx", "documentation/live_drafts/README.md",
    "documentation/live_drafts/REPORT_CHANGES.md", "documentation/live_drafts/SLIDE_OUTLINE.md",
    "documentation/live_drafts/TALK_5_MINUTES.md", "documentation/live_drafts/VIVA_LIVE.md",
    "AGENTS.md", "CLAUDE.md", "HANDOFF.md",
    # Older notes, reports and retired scripts, kept only as a record.
    "archive/ASTRA_HANDOFF.md", "archive/DEVELOPMENT_HISTORY.md", "archive/FEATURE_GUIDE.md",
    "archive/FINAL_REVIEW.md", "archive/FINAL_TEST_REPORT.md", "archive/ML_HISTORICAL_AUDIT.md",
    "archive/ML_PROGRESS.md", "archive/OPUS_HANDOFF.md", "archive/PROJECT_PROGRESS.md",
    "archive/STAGE_2_HANDOFF.md", "archive/STAGE_4_HANDOFF.md",
    "archive/check-stage.ps1", "archive/run-build.ps1",
    # The two earlier slide decks. The group presents documentation/NIDS_Final.pptx.
    "archive/AI_Network_Intrusion_Detection.pptx", "archive/NIDS_V2_Classroom.pptx",
    # Original 40-column holdout sample. The app and score export use no rows from this file.
    "data/example_ml.csv",
}


def frontend_files(packaged=None):
    """Check the Vite build record without relying on extraction timestamps."""
    message = "Missing, incomplete or stale frontend/dist. Run npm.cmd --prefix frontend run build"
    base = ROOT / "frontend"
    record = "frontend/dist/build.json"
    try:
        build = json.loads(source_bytes(record))
        inputs = {"index.html", "package.json", "package-lock.json", "vite.config.js"}
        for folder in ("src", "public"):
            inputs.update(path.relative_to(base).as_posix()
                          for path in (base / folder).rglob("*") if path.is_file())
        if packaged is not None and any("frontend/" + name not in packaged for name in inputs):
            raise ValueError("A frontend build input is missing from SOURCE_FILES.")
        if not isinstance(build, dict) or not isinstance(build.get("outputs"), dict):
            raise ValueError(message)
        outputs = build["outputs"]
        if not {"dist/index.html", "dist/favicon.svg"} <= outputs.keys():
            raise ValueError(message)
        for name in outputs:
            if name not in ("dist/index.html", "dist/favicon.svg") and not re.fullmatch(
                    r"dist/assets/[\w-]+\.(?:js|css|woff2)", name):
                raise ValueError(message)
        html = source_bytes("frontend/dist/index.html").decode()
        assets = re.findall(r'(?:src|href)="/(assets/[^"]+)"', html)
        if not assets or any("dist/" + asset not in outputs for asset in assets):
            raise ValueError(message)

        def hashes(names):
            return {name: hashlib.sha256(source_bytes("frontend/" + name)).hexdigest()
                    for name in names}

        if build.get("inputs") != hashes(inputs) or outputs != hashes(outputs):
            raise ValueError(message)
    except (OSError, ValueError) as error:
        raise ValueError(message) from error
    return [record, *("frontend/" + name for name in outputs)]


def submission_files():
    names = [folder + name for folder, files in SOURCE_FILES.items() for name in files.split()]
    if "frontend/" in SOURCE_FILES:
        names.extend(frontend_files(names))
    names.extend(REFERENCE_TEXT)
    names.extend(REFERENCE_BYTES)
    # Windows treats paths with different capitalization as the same file.
    seen = {MANIFEST.casefold()}
    for name in names:
        if (name.casefold() in seen or "\\" in name or ":" in name
                or any(part in ("", ".", "..") for part in name.split("/"))):
            raise ValueError(f"Duplicate or unsafe submission path: {name}")
        seen.add(name.casefold())
    return sorted(names)


def source_bytes(name):
    path = ROOT / name
    if not path.is_file() or path.resolve() != path:
        raise ValueError(f"Required file missing or redirected: {name}")
    data = path.read_bytes()
    expected = REFERENCE_TEXT.get(name) or REFERENCE_BYTES.get(name)
    reference = data.replace(b"\r\n", b"\n") if name in REFERENCE_TEXT else data
    if expected and hashlib.sha256(reference).hexdigest() != expected:
        raise ValueError(f"Changed reference file: {name}")
    return data


def manifest_line(name, data):
    # Standard sha256sum format, relative to the extracted NIDS folder.
    return f"{hashlib.sha256(data).hexdigest()}  {name}\n"


def add_file(archive, name, data):
    # Fixed ZIP timestamps and permissions make repeat builds reproducible.
    entry = zipfile.ZipInfo("NIDS/" + name)
    entry.create_system = 3
    entry.external_attr = 0o100644 << 16
    archive.writestr(entry, data, compress_type=zipfile.ZIP_DEFLATED)


def build_archive(output):
    if output.suffix.lower() != ".zip" or output.is_symlink():
        raise ValueError("Choose a regular .zip output file.")
    # Assemble the small compressed ZIP before creating any output on disk.
    buffer = io.BytesIO()
    lines = []
    with zipfile.ZipFile(buffer, "w") as archive:
        for name in submission_files():
            data = source_bytes(name)
            add_file(archive, name, data)
            lines.append(manifest_line(name, data))
        add_file(archive, MANIFEST, "".join(lines).encode("utf-8"))
    output.parent.mkdir(parents=True, exist_ok=True)
    try:
        with output.open("xb") as stream:
            stream.write(buffer.getbuffer())
    except FileExistsError:
        if (not output.is_file() or output.stat().st_size != buffer.tell()
                or output.read_bytes() != buffer.getvalue()):
            raise ValueError(f"File exists. Choose a new --output path: {output}") from None


def verify_archive(output):
    """Read every archived byte, including its ZIP CRC, and check against local files."""
    names = submission_files()
    with zipfile.ZipFile(output) as archive:
        expected = ["NIDS/" + name for name in [*names, MANIFEST]]
        if sorted(archive.namelist()) != sorted(expected):
            raise ValueError("Unexpected, duplicate or missing archive entries.")
        for entry in archive.infolist():
            # An extractor must see each name exactly as listed, as a regular file.
            if (entry.orig_filename != entry.filename
                    or stat.S_IFMT(entry.external_attr >> 16) not in (0, stat.S_IFREG)):
                raise ValueError(f"Unsafe archive entry: {entry.filename}")
        lines = []
        for name in names:
            data = source_bytes(name)
            entry = archive.getinfo("NIDS/" + name)
            if entry.file_size != len(data) or archive.read(entry) != data:
                raise ValueError(f"Archive differs from project file: {name}")
            lines.append(manifest_line(name, data))
        manifest = "".join(lines).encode("utf-8")
        entry = archive.getinfo("NIDS/" + MANIFEST)
        if entry.file_size != len(manifest) or archive.read(entry) != manifest:
            raise ValueError(f"Incorrect {MANIFEST} in archive.")
    return len(names)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT,
                        help=f"Archive path (default: submission/{DEFAULT_OUTPUT.name})")
    parser.add_argument("--verify", action="store_true",
                        help="Only check the existing ZIP against the current project.")
    args = parser.parse_args()
    try:
        if not args.verify:
            build_archive(args.output)
        count = verify_archive(args.output)
        with args.output.open("rb") as stream:
            digest = hashlib.file_digest(stream, "sha256").hexdigest()
    except (OSError, ValueError, RuntimeError, zipfile.BadZipFile, zlib.error) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    print(f"Verified {count} project files and NIDS/{MANIFEST} in {args.output}")
    print(f"ZIP SHA-256: {digest}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
