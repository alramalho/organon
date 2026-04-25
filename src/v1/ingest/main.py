import argparse
from pathlib import Path
from .dataset_loaders import enterprisebench
from .entity_index import EntityIndex
from .page_writer import write_page
from .communication_processor import process_communication


def run(dataset_path: str, output_dir: str):
    dataset = Path(dataset_path)
    output = Path(output_dir)
    output.mkdir(parents=True, exist_ok=True)

    print(f"Loading dataset from {dataset}")
    entities, comms = enterprisebench.load(str(dataset))
    print(f"  {len(entities)} entities, {len(comms)} communications")

    print("Building entity index...")
    entity_index = EntityIndex.from_records(entities)

    # Phase 1: batch — write all entity pages
    print(f"Phase 1: writing {len(entities)} entity pages...")
    for i, record in enumerate(entities):
        write_page(record, entity_index, output)
        if (i + 1) % 100 == 0:
            print(f"  {i + 1}/{len(entities)}")
    print(f"  Done. {len(entities)} pages written.")

    # Phase 2: sequential — process communications chronologically
    print(f"Phase 2: processing {len(comms)} communications...")
    for i, comm in enumerate(comms):
        process_communication(comm, entity_index, output)
        if (i + 1) % 100 == 0:
            print(f"  {i + 1}/{len(comms)}")
    print(f"  Done. {len(comms)} communications processed.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("dataset_path", help="Path to dataset (e.g. EnterpriseBench/)")
    parser.add_argument("--output", default="output/", help="Output directory for .md pages")
    args = parser.parse_args()
    run(args.dataset_path, args.output)
