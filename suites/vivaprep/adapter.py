"""VivaPrep adapter: translates VivaPrep's /ask response into RunRecord fields.

Mapping rules: docs/DECISIONS.md D002, D004.
"""

from framework.run_record import Citation, RetrievedChunk


def parse_ask_response(body):
    """Turn a VivaPrep /ask response body (dict) into a dict of RunRecord fields."""

    chunks = body["chunks"]

    # 1. Retrieved chunks. VivaPrep sends them sorted by score but without a rank,
    #    so rank = position in the list, starting at 1 (D004).
    retrieved_contexts = []
    for position, chunk in enumerate(chunks, start=1):
        retrieved_chunk = RetrievedChunk(
            text=chunk["text"],
            source_id=chunk["chunk_id"],
            rank=position,
            score=chunk["score"],
            metadata={
                "session": chunk["session"],
                "subtopic": chunk["subtopic"],
                "heading_path": chunk["heading_path"],
            },
        )
        retrieved_contexts.append(retrieved_chunk)

    # 2. Citations. VivaPrep's "block" is the 1-based position of the cited chunk in `chunks`.
    #    Translate it to that chunk's ID; if it points outside the list, source_id is None (D004).
    citations = []
    for vivaprep_citation in body["answer"]["citations"]:
        block = vivaprep_citation["block"]
        if 1 <= block <= len(chunks):
            source_id = chunks[block - 1]["chunk_id"]  # block 1 is chunks[0]
        else:
            source_id = None
        citation = Citation(source_id=source_id, quote=vivaprep_citation["quote"])
        citations.append(citation)

    # 3. RunRecord fields this response provides. The runner adds the rest
    #    (IDs, timestamps, measured latency_s, status, ...).
    return {
        "response": body["answer"]["answer"],
        "citations": citations,
        "retrieved_contexts": retrieved_contexts,
        "cost_usd": body["cost_usd"],
        "app_latency_s": body["latency_s"],  # VivaPrep's own timing; latency_s is measured by the runner
        "raw_response": body,
    }
