#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
REPO_DIR="$(cd -- "$SCRIPT_DIR/../.." && pwd)"

if [[ $# -ne 4 ]]; then
    echo "Usage: $0 <experiment.tar.gz> <duration-seconds> <attack-start-seconds> <attack-end-seconds>" >&2
    exit 2
fi

EXPFILE="$(realpath "$1")"
EXPERIMENT_DURATION="$2"
ATTACK_START="$3"
ATTACK_END="$4"

if [[ ! -f "$EXPFILE" ]]; then
    echo "Experiment archive not found: $EXPFILE" >&2
    exit 1
fi
if ! [[ "$EXPERIMENT_DURATION" =~ ^[1-9][0-9]*$ ]] ||
   ! [[ "$ATTACK_START" =~ ^[0-9]+$ ]] ||
   ! [[ "$ATTACK_END" =~ ^[0-9]+$ ]] ||
   (( ATTACK_END <= ATTACK_START )); then
    echo "Duration and attack times must be integer seconds, with attack end after attack start." >&2
    exit 2
fi

TMP_DIR="$(mktemp -d)"
trap 'rm -rf -- "$TMP_DIR"' EXIT

echo "Analyzing client response data..."
python3 "$REPO_DIR/scripts/clients-analysis/client_metrics.py" \
    "$EXPFILE" \
    --attack "$ATTACK_START" \
    --postattack "$ATTACK_END" \
    --output "$TMP_DIR/merged_data.csv"

echo "Extracting webserver capture and experiment start time..."
tar -xzf "$EXPFILE" -C "$TMP_DIR" --wildcards '*server*' '*MENTORED_READY.txt'
START_TIMESTAMP="$(<"$TMP_DIR/MENTORED_READY.txt")"
if ! [[ "$START_TIMESTAMP" =~ ^[0-9]+$ ]]; then
    echo "Invalid experiment start timestamp: $START_TIMESTAMP" >&2
    exit 1
fi

g++ -O3 "$SCRIPT_DIR/pcap_to_csv.cpp" -lpcap -o "$TMP_DIR/pcap_to_csv"
shopt -s nullglob
pcap_found=false
while IFS= read -r -d '' archive; do
    extracted_dir="$TMP_DIR/$(basename "$archive").files"
    mkdir -p "$extracted_dir"
    tar -xf "$archive" -C "$extracted_dir"

    while IFS= read -r -d '' capture; do
        pcap_found=true
        packet_csv="$TMP_DIR/packets.csv"
        output_file="$SCRIPT_DIR/output_1s_$(date +%Y-%m-%d_%H-%M-%S).png"
        echo "Converting and analyzing $capture..."
        "$TMP_DIR/pcap_to_csv" "$capture" "$packet_csv"
        python3 "$SCRIPT_DIR/analyze_output_pcap.py" \
            --input_file "$packet_csv" \
            --unix_timestamp "$START_TIMESTAMP" \
            --expected_time "$EXPERIMENT_DURATION" \
            --client-data "$TMP_DIR/merged_data.csv" \
            --output "$output_file"
    done < <(find "$extracted_dir" -type f -name '*.pcapng' -print0)
done < <(find "$TMP_DIR" -maxdepth 2 -type f -name '*server*.tar' -print0)

if [[ "$pcap_found" != true ]]; then
    echo "No .pcapng capture found in the webserver archive." >&2
    exit 1
fi

echo "Experiment analysis finished."
