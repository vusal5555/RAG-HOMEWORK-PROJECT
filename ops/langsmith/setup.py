import json
from pathlib import Path

from dotenv import load_dotenv
from langsmith import Client

load_dotenv()

client = Client()

DATASET_NAME = "helix-rag-v1.0"

TEST_SET_PATH = Path("src/evals/test_set.json")


def load_test_set():
    with open(TEST_SET_PATH, "r", encoding="utf-8") as f:
        data = json.load(f)

        queries = data["queries"]

        return queries


def prepare_dataset(queries: list[dict]):
    dataset_items = []
    for query in queries:
        examples = {
            "inputs": {
                "query": query["query"],
            },
            "outputs": {
                "ground_truth_answer": query["ground_truth_answer"],
                "expected_sources": query["expected_sources"],
                "notes": query["notes"],
            },
            "metadata": {
                "question_id": query["id"],
                "difficulty": query["difficulty"],
                "category": query["category"],
            },
        }
        dataset_items.append(examples)

    return dataset_items


def create_dataset(dataset_items: list[dict]):

    if client.has_dataset(dataset_name=DATASET_NAME):
        dataset = client.read_dataset(dataset_name=DATASET_NAME)
    else:
        dataset = client.create_dataset(
            dataset_name=DATASET_NAME,
            description="A dataset of queries and their expected answers",
        )

    existing_examples = client.list_examples(dataset_name=DATASET_NAME)
    existing_example_ids = {
        example.metadata["question_id"] for example in existing_examples
    }

    new_examples = [
        example
        for example in dataset_items
        if example["metadata"]["question_id"] not in existing_example_ids
    ]
    if new_examples:
        client.create_examples(dataset_id=dataset.id, examples=new_examples)

    return dataset


if __name__ == "__main__":
    queries = load_test_set()
    dataset_items = prepare_dataset(queries)
    dataset = create_dataset(dataset_items)
    print(f"Dataset created: {dataset.name}")
