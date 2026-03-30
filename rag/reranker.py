from sentence_transformers import CrossEncoder
from langchain_core.documents import Document

_reranker = None

def get_reranker():
    global _reranker
    if _reranker is None:
        _reranker = CrossEncoder("cross-encoder/ms-marco-MiniLM-L-6-v2")
    return _reranker

def rerank_documentos(consulta: str, documentos: list, top_k: int = 4) -> list:
    """
    Re-clasifica los documentos por relevancia real usando CrossEncoder.
    """
    if not documentos:
        return []

    reranker = get_reranker()
    pares = [[consulta, doc.page_content] for doc in documentos]
    scores = reranker.predict(pares)

    docs_con_score = list(zip(documentos, scores))
    docs_ordenados = sorted(docs_con_score, key=lambda x: x[1], reverse=True)

    return [doc for doc, score in docs_ordenados[:top_k]]