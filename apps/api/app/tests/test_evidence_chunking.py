import pytest
from app.legal.evidence_extractors import chunk_text

def test_chunk_text_empty():
    assert chunk_text("") == []

def test_chunk_text_whitespace():
    assert chunk_text("   \n  \t  ") == ["   \n  \t  "]

def test_chunk_text_shorter_than_chunk_size():
    assert chunk_text("hello", max_chars=10, overlap_chars=2) == ["hello"]

def test_chunk_text_exactly_chunk_size():
    assert chunk_text("hello world", max_chars=11, overlap_chars=2) == ["hello world"]

def test_chunk_text_chunk_size_plus_one():
    text = "hello world!"
    chunks = chunk_text(text, max_chars=11, overlap_chars=2)
    # len=12, max=11, overlap=2
    # chunk1: "hello world" (ends at 11, len=11)
    # no newline/period inside "hello world" except if it tries to break?
    # wait, "hello world!" has no . or \n
    # chunk1 end=11: "hello world"
    # start = 11 - 2 = 9
    # chunk2 end=12: "ld!"
    # chunks: ["hello world", "ld!"]
    assert len(chunks) == 2
    assert "".join(chunks).startswith("hello world")

def test_chunk_text_final_partial_chunk():
    text = "A" * 15
    chunks = chunk_text(text, max_chars=10, overlap_chars=5)
    assert len(chunks) == 2
    assert chunks[0] == "A" * 10
    assert chunks[1] == "A" * 10

def test_chunk_text_very_long_single_line():
    text = "A" * 10000
    chunks = chunk_text(text, max_chars=2000, overlap_chars=200)
    assert len(chunks) > 1
    # Check that it covers all text and terminates
    # 2000 chars per chunk, progressing by 1800 chars.
    # 10000 / 1800 ~= 6 chunks
    assert len(chunks) == 6

def test_chunk_text_whitespace_heavy_legal():
    text = "Section 73 of the Indian Contract Act, 1872...\n\n" * 100
    chunks = chunk_text(text, max_chars=500, overlap_chars=50)
    assert len(chunks) > 1
    # Check that the last chunk is not empty and the test finishes
    assert all(len(c) > 0 for c in chunks)

def test_chunk_text_unicode():
    text = "₹3,00,000" * 1000
    chunks = chunk_text(text, max_chars=500, overlap_chars=50)
    assert len(chunks) > 1
    assert "₹" in chunks[0]

def test_chunk_invalid_parameters():
    with pytest.raises(ValueError):
        chunk_text("test", max_chars=0)
    with pytest.raises(ValueError):
        chunk_text("test", max_chars=-5)
    with pytest.raises(ValueError):
        chunk_text("test", overlap_chars=-1)
    with pytest.raises(ValueError):
        chunk_text("test", max_chars=10, overlap_chars=10)
    with pytest.raises(ValueError):
        chunk_text("test", max_chars=10, overlap_chars=15)

def test_chunk_terminal_overlap_regression():
    # The original bug: when end == len(text), start = end - overlap, loops forever.
    # We reproduce the conditions where end reaches exactly len(text).
    text = "A" * 100
    # chunk_size=90, overlap=10
    # iter1: start=0, end=90. next_start=80.
    # iter2: start=80, end=min(80+90, 100)=100.
    # Without fix, next_start = 100 - 10 = 90.
    # iter3: start=90, end=min(90+90, 100)=100.
    # next_start = 100 - 10 = 90. INFINITE LOOP.
    
    # We verify it doesn't loop infinitely using an aggressive timeout or just running it 
    # (if it loops infinitely, pytest will hang, but our fix should prevent it).
    chunks = chunk_text(text, max_chars=90, overlap_chars=10)
    assert len(chunks) == 2
    assert chunks[0] == "A" * 90
    assert chunks[1] == "A" * 20 # from 80 to 100

def test_chunk_bounded_invariant_many_lengths():
    """
    Test multiple input lengths and configurations to guarantee bounded,
    progressing, well-behaved chunking.
    """
    for length in [10, 50, 99, 100, 101, 200, 1000]:
        for max_chars in [10, 50, 100]:
            for overlap in [0, 5, 20]:
                if overlap >= max_chars:
                    continue
                    
                text = "x" * length
                chunks = chunk_text(text, max_chars=max_chars, overlap_chars=overlap)
                
                # Invariants:
                # 1. No empty chunks
                assert all(len(c) > 0 for c in chunks)
                
                # 2. Maximum size bounded
                assert all(len(c) <= max_chars for c in chunks)
                
                # 3. Correct number of chunks (approx)
                if length > 0:
                    effective_step = max_chars - overlap
                    max_expected = (length // effective_step) + 2
                    assert len(chunks) <= max_expected

def test_large_text_chunking():
    """Test 2 MB synthetic text to ensure it completes and memory is well-behaved."""
    text = "This is a sentence. " * 100000  # 2,000,000 characters
    chunks = chunk_text(text, max_chars=2000, overlap_chars=200)
    
    # Approx 2,000,000 / 1800 = ~1112 chunks
    assert 1000 < len(chunks) < 1200
    assert chunks[-1].endswith(".") or chunks[-1].endswith(" ")
