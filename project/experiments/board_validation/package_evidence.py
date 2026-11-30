"""Package an independently reproducible snapshot after the physical tests finish."""
import argparse
import hashlib
import re
from statistics import median
from pathlib import Path
from tempfile import NamedTemporaryFile
from zipfile import ZIP_DEFLATED, ZipFile

from controls import ALT, CACHE, HERE, HOLDOUT, LARGE, PROJECT, RUNS, read_csv
from controls import save
from routed_controls import extract


def files_at(source, destination):
    for path in sorted(source.rglob("*")):
        relative = path.relative_to(source)
        if not path.is_file() or path.is_symlink():
            continue
        if any(part.startswith(".") or part.startswith("converge") or part == "__pycache__" for part in relative.parts):
            continue
        yield path, destination / relative


def verify_bundle(bundle):
    for line in (bundle / "SHA256SUMS").read_text().splitlines():
        digest, filename = line.split(None, 1)
        data = (bundle / filename.strip()).read_bytes()
        if hashlib.sha256(data).hexdigest() != digest:
            raise ValueError(f"Bundle digest mismatch in {bundle.name}/{filename}")


def verify_board_session(row):
    session = RUNS / row["configuration"] / row["session"]
    trials = read_csv(session/"timing.csv")
    assert [t["run"] for t in trials] == [str(i) for i in range(1,11)]
    kernel, total = [], []
    for i in range(11):
        log=(session/f"run_{i}.log").read_text()
        assert "TEST PASSED: 0 mismatches" in log and "Execution mode: hardware" in log
        if row["configuration"]==ALT:
            # This early host prints the lane/buffer values. Its wrapper saves the full identity.
            config=(session/"configuration.txt").read_text()
            assert config==(session.parent/"configuration.txt").read_text() and ALT in config
            assert "iterations=1000 point_lanes=2" in log and "BRAM point buffer: 2048 points" in log
        else:
            assert f'Configuration: {row["configuration"]};' in log
        t=re.findall(r"Kernel event time: ([\d.]+) us; transfers \+ kernel \+ readback: ([\d.]+) us",log)
        assert len(t)==1
        if i:
            assert t[0]==(trials[i-1]["kernel_us"],trials[i-1]["transfers_kernel_readback_us"])
            kernel.append(float(t[0][0])/1000)
            total.append(float(t[0][1])/1000)
    assert [median(kernel), min(kernel), max(kernel), median(total)] == [
        float(row[k]) for k in ("median_ms","min_ms","max_ms","total_median_ms")]


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("frozen_build", type=Path, help="Source tree staged for the original eight board images")
    cli.add_argument("destination", type=Path)
    cli.add_argument("--snapshot", action="store_true", help="Archive currently verified data and available packages while physical runs are pending")
    args = cli.parse_args()
    build = args.frozen_build.resolve()
    dest = args.destination.resolve()
    root = Path("project")
    required = [HERE / f for f in ("FPGA_Kmeans_board_report.pdf", "marked_proposal.pdf", "restored_boot.txt", "residency_contrasts.csv")]
    if args.snapshot:
        required = [HERE/"verified_board_snapshot.pdf", HERE/"marked_proposal.pdf"]
    for file in required:
        if not file.is_file():
            raise FileNotFoundError(file)
    frozen = [r["configuration"] for r in read_csv(RUNS / "build_manifest.csv")]
    results = read_csv(HERE / "fixed_work_all.csv")
    for row in results:
        verify_board_session(row)
    measured = {r["configuration"] for r in results}
    expected=set(frozen) | {ALT, CACHE, LARGE, *HOLDOUT}
    assert set(frozen) <= measured <= expected
    if not args.snapshot:
        assert measured == expected
        assert {int(r["clock_MHz"]) for r in read_csv(HERE / "ddr_same_board.csv")} == {100, 150, 200, 300}

    for spec in (RUNS / frozen[0] / "evidence/source.sha256").read_text().splitlines():
        digest, name = spec.split(None, 1)
        src = build / "experiments/clock_buffer_grid/src" / Path(name).name
        assert hashlib.sha256(src.read_bytes()).hexdigest() == digest, src
    bundles = sorted(p for p in RUNS.iterdir() if p.is_dir() and (p / "SHA256SUMS").is_file())
    save("routed_controls.csv", [extract(b.name) for b in bundles if b.name in expected])
    for b in bundles:
        verify_bundle(b)
        if b.name in measured:
            for filename in ("points.csv", "initial_centers.csv"):
                assert (b / "data" / filename).read_bytes() == (PROJECT / "data/pendigits" / filename).read_bytes(), (b.name, filename)
    sources = [(build, root / "frozen_build"), (HERE, root / HERE.relative_to(PROJECT)),
               (PROJECT / "data/pendigits", root / "data/pendigits")]
    for name in ("ddr_read_bench", "alternating_cluster_state/src", "clock_buffer_grid/latest"):
        rel = Path("experiments") / name
        sources.append((PROJECT / rel, root / rel))
    for b in bundles:
        sources.append((b, root / "all the runs" / b.name))

    # Keep scratch/intermediate artifacts and authentication material outside the archive.
    with NamedTemporaryFile(dir=dest.parent, suffix=".zip", delete=False) as tmp:
        temp_path = Path(tmp.name)
    try:
        with ZipFile(temp_path, "w", compression=ZIP_DEFLATED, compresslevel=4) as archive:
            archive.write(HERE / "README.md", "START HERE.md")
            grid = PROJECT / "experiments/clock_buffer_grid"
            for filename in ("STUDY.md","plot_grid.py","frontier_stages.py","extra_workers.py"):
                archive.write(grid / filename,root / grid.relative_to(PROJECT) / filename)
            for path,target in files_at(PROJECT/"K-means Drive Handoff/Code/grid",root/"grid_scripts"):
                archive.write(path,target)
            if args.snapshot:
                archive.writestr("SNAPSHOT.txt","Interim archive. Open project/experiments/board_validation/verified_board_snapshot.pdf for measured results.\nUnmeasured images can be staged for future runs.\nOutstanding K-means measurements:\n"+"\n".join(sorted(expected-measured))+"\n")
            for f in RUNS.iterdir():
                if f.is_file() and f.suffix in (".md", ".csv"):
                    archive.write(f, root / "all the runs" / f.name)
            for source, address in sources:
                if not source.is_dir():
                    raise FileNotFoundError(source)
                for path, target in files_at(source, address):
                    if not args.snapshot and path == HERE/"verified_board_snapshot.pdf":
                        continue
                    archive.write(path, target)
        with ZipFile(temp_path) as archive:
            assert archive.testzip() is None
            names = archive.namelist()
            assert len(names) == len(set(names))
            assert all((root / "all the runs" / name / "a.xclbin").as_posix() in names for name in measured)
        temp_path.replace(dest)
    finally:
        temp_path.unlink(missing_ok=True)
    digest = hashlib.sha256(dest.read_bytes()).hexdigest()
    dest.with_suffix(".sha256").write_text(f"{digest}  {dest.name}\n")
    print(f"{len(measured)} verified K-means designs, {len(bundles)} board bundles, {len(names)} archive entries", flush=True)
    print(dest, dest.stat().st_size, digest, flush=True)


if __name__ == "__main__":
    main()
