from rag_homework.pipeline import main


def test_generate():
    response = main("How much does the Pro plan cost?")
    result = response["response"]

    assert isinstance(result["answer"], str)
    assert result["answer"].strip() != ""
    assert all(isinstance(source, str) for source in result["sources"])
    assert result["confidence"] in ["high", "medium", "low"]
