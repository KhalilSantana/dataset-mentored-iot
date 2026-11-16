import argparse
import io
import logging
import sys
import tarfile
from pathlib import PurePosixPath

import numpy as np
import pandas as pd


logger = logging.getLogger(__name__)


def read_client_metrics(experiment_file):
    client_frames = []
    with tarfile.open(experiment_file, "r:gz") as experiment:
        client_archives = [
            member
            for member in experiment.getmembers()
            if member.isfile()
            and member.name.endswith(".tar")
            and len(PurePosixPath(member.name).parts) == 2
            and PurePosixPath(member.name).parts[0].startswith("client")
        ]

        for member in client_archives:
            actor = PurePosixPath(member.name).parts[0]
            nested_archive = experiment.extractfile(member)
            if nested_archive is None:
                raise ValueError(f"Unable to read client archive: {member.name}")

            with tarfile.open(fileobj=nested_archive, mode="r:") as client_tar:
                csv_member = next(
                    (
                        entry
                        for entry in client_tar.getmembers()
                        if entry.isfile()
                        and entry.name in (
                            "results/client_metrics.csv",
                            "app/results/client_delay.csv",
                        )
                    ),
                    None,
                )
                if csv_member is None:
                    logger.warning("No client metrics CSV found in %s", member.name)
                    continue

                csv_file = client_tar.extractfile(csv_member)
                if csv_file is None:
                    raise ValueError(f"Unable to read {csv_member.name} in {member.name}")
                frame = pd.read_csv(io.BytesIO(csv_file.read()))

            required_columns = {"time", "delay (seconds)"}
            missing_columns = required_columns - set(frame.columns)
            if missing_columns:
                raise ValueError(
                    f"{member.name} is missing CSV columns: {', '.join(sorted(missing_columns))}"
                )

            frame["time"] = pd.to_numeric(frame["time"], errors="coerce")
            frame = frame.dropna(subset=["time"]).copy()
            frame["client"] = actor
            client_frames.append(frame)

    if not client_frames:
        raise ValueError("No client metrics CSVs were found in the experiment archive")
    return pd.concat(client_frames, ignore_index=True)


def summarize_clients(data, attack_start, attack_end):
    numeric_delays = pd.to_numeric(data["delay (seconds)"], errors="coerce")
    finite_delays = numeric_delays.where(np.isfinite(numeric_delays))
    intervals = (
        ("Before", data["time"] < attack_start),
        ("During", (data["time"] >= attack_start) & (data["time"] < attack_end)),
        ("After", data["time"] >= attack_end),
    )

    for label, mask in intervals:
        delays = finite_delays[mask]
        valid_delays = delays.dropna()
        errors = int(delays.isna().sum())
        mean = valid_delays.mean()
        mean_text = f"{mean:.3f}" if pd.notna(mean) else "N/A"
        if label == "Before":
            interval = f"Before {attack_start:g} seconds"
        elif label == "During":
            interval = f"{attack_start:g} - {attack_end:g} seconds"
        else:
            interval = f"After {attack_end:g} seconds"
        logger.info(
            "Average time for client response (%s): %s - %s errors",
            interval,
            mean_text,
            errors,
        )


def main():
    parser = argparse.ArgumentParser(description="Analyze client response metrics in an experiment archive")
    parser.add_argument("experiment_file", help="Experiment archive (.tar.gz)")
    parser.add_argument("-a", "--attack", type=float, default=60, help="Attack start, seconds after experiment start")
    parser.add_argument("-p", "--postattack", type=float, default=120, help="Attack end, seconds after experiment start")
    parser.add_argument("-o", "--output", help="Write merged client metrics CSV to this path")
    parser.add_argument("-d", "--debug", action="store_true", help="Enable debug logging")
    args = parser.parse_args()

    if args.attack < 0 or args.postattack <= args.attack:
        parser.error("attack end must be greater than a non-negative attack start")

    logging.basicConfig(
        stream=sys.stdout,
        level=logging.DEBUG if args.debug else logging.INFO,
        format="%(levelname)s - %(message)s",
    )

    data = read_client_metrics(args.experiment_file)
    if args.output:
        data.to_csv(args.output, index=False)
        logger.info("Merged client metrics written to %s", args.output)
    summarize_clients(data, args.attack, args.postattack)


if __name__ == "__main__":
    main()
