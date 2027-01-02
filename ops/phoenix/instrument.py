from dotenv import load_dotenv
from phoenix.otel import register

from ops.langsmith.setup import load_test_set
from src.rag_homework.pipeline import main

load_dotenv()

sample_ids = [
    "Q001",
    "Q017",
    "Q018",
    "Q029",
    "Q032",
    "Q037",
    "Q039",
    "Q040",
    "Q043",
    "Q044",
]

test_sets = load_test_set()


sample_test_Set = [test_set for test_set in test_sets if test_set["id"] in sample_ids]


tracer_provider = register(
    project_name="helix-rag-checkpoint-3-v6",
    endpoint="http://localhost:6006/v1/traces",
    protocol="http/protobuf",
    auto_instrument=True,
)


tracer = tracer_provider.get_tracer("helix-rag")

for test_set in sample_test_Set:
    with tracer.start_as_current_span("RAG Pipeline") as span:
        span.set_attribute("question_id", test_set["id"])
        span.set_attribute("query", test_set["query"])

        result = main(
            query=test_set["query"],
            use_reranking=True,
        )
        print(test_set["id"], result["response"]["answer"])


tracer_provider.force_flush()
