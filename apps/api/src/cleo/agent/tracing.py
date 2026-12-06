"""LangSmith runs of Cléo's own steps. Only masked text goes in, never the customer_ref.

With LANGSMITH_TRACING off (tests) these runs are not sent anywhere.
"""

from langsmith import trace

from cleo.domain.tenant import Tenant


def trace_block(tenant: Tenant, guardrail: str, text: str, codes: list[str]) -> None:
    """A run that shows what a guardrail blocked and why, to find it in LangSmith by its tag."""
    tags = [tenant.slug, "guardrail"]
    with trace(
        guardrail, inputs={"text": text}, tags=tags, metadata={"tenant": tenant.slug}
    ) as run:
        run.end(outputs={"blocked": codes})
