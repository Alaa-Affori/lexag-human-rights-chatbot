"""Embed the chunks of each chunking method and store them in Chroma (one collection per method)."""
import sys
import time

import torch

from langchain_chroma import Chroma
from langchain_huggingface import HuggingFaceEmbeddings

from chunking import METHODS, ROOT, chunk_all, load_documents

VECTORSTORE_DIR = ROOT / "data" / "vectorstore"
MODEL_NAME = "BAAI/bge-small-en-v1.5"  # free, runs locally, reads up to 512 tokens (~2000 characters)
# bge models work better when the QUESTION (not the chunk) starts with this instruction.
QUERY_PROMPT = "Represent this sentence for searching relevant passages: "
BATCH_SIZE = 200  # chunks stored per step (small, to use little memory)


CPU_THREADS = 4  # use only half of the 8 cores, so the laptop does not overheat


def get_embeddings():
    torch.set_num_threads(CPU_THREADS)
    return HuggingFaceEmbeddings(
        model_name=MODEL_NAME,
        model_kwargs={"device": "cpu"},
        encode_kwargs={"normalize_embeddings": True, "batch_size": 16},
        query_encode_kwargs={"normalize_embeddings": True, "prompt": QUERY_PROMPT},
    )


# Standard short names that users type but the model does not always understand
# (e.g. "ICESCR"). Only well-known names; nicknames like "Bangkok Rules" are used only
# when the document's own text uses them.
SHORT_NAMES = {
    "doc_001": "Charter of the United Nations",
    "doc_002": "Convention on the Elimination of All Forms of Discrimination against Women",
    "doc_003": "Optional Protocol to CEDAW",
    "doc_009": "UNTOC, Palermo Convention",
    "doc_010": "Palermo Protocol, Trafficking Protocol",
    "doc_011": "Migrant Smuggling Protocol",
    "doc_012": "Bangkok Rules",
    "doc_013": "ICC Statute",
    "doc_015": "Genocide Convention",
    "doc_024": "VCLT",
    "doc_027": "OPSC, Optional Protocol to the CRC on the sale of children",
    "doc_028": "UDHR",
    "doc_029": "ICESCR",
    "doc_030": "OP-ICESCR",
    "doc_031": "ICCPR",
    "doc_032": "First Optional Protocol to the ICCPR",
    "doc_033": "Second Optional Protocol to the ICCPR, abolition of the death penalty",
    "doc_053": "CRC, UNCRC",
    "doc_055": "OPAC, Optional Protocol to the CRC on children in armed conflict",
    "doc_056": "1951 Refugee Convention",
    "doc_057": "1967 Refugee Protocol",
    "doc_060": "CAT, UNCAT, Torture Convention",
    "doc_062": "OPCAT",
    "doc_063": "ICPPED, Enforced Disappearance Convention",
    "doc_067": "ICERD, CERD",
    "doc_080": "CRPD, Convention on the Rights of Persons with Disabilities",
    "doc_083": "VCCR",
    "doc_089": "First Geneva Convention, Geneva Convention I",
    "doc_090": "Second Geneva Convention, Geneva Convention II",
    "doc_091": "Third Geneva Convention, Geneva Convention III",
    "doc_092": "Fourth Geneva Convention, Geneva Convention IV",
    "doc_093": "Additional Protocol I",
    "doc_094": "Additional Protocol II",
    "doc_095": "Additional Protocol III",
    "doc_099": "Oxford Manual",
    "doc_133": "Beijing Rules",
    "doc_132": "Riyadh Guidelines",
    "doc_135": "UNDRIP",
    "doc_136": "ILO Convention No. 87",
    "doc_137": "ILO Convention No. 98",
    "doc_134": "ILO Convention No. 169",
    "doc_141": "ILO Convention No. 29",
    "doc_142": "ILO Convention No. 100",
    "doc_143": "ILO Convention No. 105",
    "doc_144": "ILO Convention No. 111",
    "doc_046": "ILO Convention No. 182, Worst Forms of Child Labour",
    "doc_149": "ICMW, Migrant Workers Convention",
}


def text_to_embed(chunk):
    """The title (and short names like "ICESCR") is added in front, because many chunks
    (e.g. "Article 5 ...") do not say which document they come from."""
    title = chunk["title"]
    if chunk["doc_id"] in SHORT_NAMES:
        title += f" ({SHORT_NAMES[chunk['doc_id']]})"
    return f"{title}\n{chunk['text']}"


def metadata(chunk):
    # Chroma does not accept None, so a chunk without an article gets "".
    return {"doc_id": chunk["doc_id"], "title": chunk["title"], "url": chunk["url"],
            "article": chunk["article"] or "", "text": chunk["text"]}


def get_store(method, embeddings):
    return Chroma(
        collection_name=f"lexag_{method}",
        embedding_function=embeddings,
        persist_directory=str(VECTORSTORE_DIR),
        collection_metadata={"hnsw:space": "cosine"},
    )


def build_store(method, docs, embeddings):
    """(Re)build the collection of one method from scratch, so running twice gives no duplicates."""
    get_store(method, embeddings).delete_collection()
    store = get_store(method, embeddings)
    chunks = chunk_all(docs, method)
    for i in range(0, len(chunks), BATCH_SIZE):
        batch = chunks[i:i + BATCH_SIZE]
        store.add_texts(
            texts=[text_to_embed(c) for c in batch],
            metadatas=[metadata(c) for c in batch],
            ids=[c["chunk_id"] for c in batch],
        )
        print(f"  {method}: {min(i + BATCH_SIZE, len(chunks))}/{len(chunks)} chunks", end="\r")
    print()
    return store


if __name__ == "__main__":
    # Usage: python embedding.py              -> build every method that is not complete yet
    #        python embedding.py C_article    -> (re)build only this method
    #        python embedding.py --force      -> rebuild every method
    args = sys.argv[1:]
    force = "--force" in args
    chosen = [a for a in args if a in METHODS] or list(METHODS)
    docs = load_documents()
    embeddings = get_embeddings()
    for method in chosen:
        expected = len(chunk_all(docs, method))
        stored = get_store(method, embeddings)._collection.count()
        if stored == expected and not force and method not in args:
            print(f"{method}: already complete ({stored} chunks), skipped")
            continue
        start = time.time()
        store = build_store(method, docs, embeddings)
        print(f"{method}: {store._collection.count()} chunks stored in {time.time() - start:.0f} s")
