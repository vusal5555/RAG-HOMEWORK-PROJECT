import great_expectations as gx
from great_expectations.expectations.core import (
    ExpectColumnMedianToBeBetween,
    ExpectColumnValuesToBeBetween,
    ExpectColumnValuesToBeUnique,
    ExpectColumnValuesToNotBeNull,
    ExpectColumnValuesToNotMatchRegex,
)

regex_patterns = {
    r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b": "[EMAIL]",
    r"\b\d{3}-\d{2}-\d{4}\b": "[SSN]",
    r"\b(?:\d[ -]?){12,18}\d\b": "[CREDIT_CARD]",
    r"(?<!\d)(?:\+?1[ .-]?)?\(?\d{3}\)?[ .-]?\d{3}[ .-]?\d{4}(?!\d)": "[US_PHONE]",
}


def create_expectation_suite():

    suite = gx.ExpectationSuite(
        name="helix_data_quality",
    )

    suite.add_expectation(ExpectColumnValuesToNotBeNull(column="doc_id"))
    suite.add_expectation(ExpectColumnValuesToBeUnique(column="chunk_id"))
    suite.add_expectation(ExpectColumnValuesToNotBeNull(column="content"))
    suite.add_expectation(ExpectColumnValuesToNotBeNull(column="source"))
    suite.add_expectation(ExpectColumnValuesToNotBeNull(column="chunk_id"))
    suite.add_expectation(
        ExpectColumnValuesToBeBetween(
            column="chunk_length", min_value=1, max_value=1000
        )
    )
    suite.add_expectation(
        ExpectColumnMedianToBeBetween(
            column="chunk_length", min_value=600, max_value=1000
        )
    )
    for pattern in regex_patterns:
        suite.add_expectation(
            ExpectColumnValuesToNotMatchRegex(
                column="content",
                regex=pattern,
            )
        )

    return suite


def create_embeddings_suite():
    suite = gx.ExpectationSuite(
        name="helix_embeddings_quality",
    )
    suite.add_expectation(ExpectColumnValuesToNotBeNull(column="embedding_dimension"))
    suite.add_expectation(
        ExpectColumnValuesToBeBetween(
            column="embedding_dimension", min_value=1536, max_value=1536
        )
    )
    return suite
