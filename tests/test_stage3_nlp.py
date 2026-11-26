"""Stage 3 tests for the free offline NLP analyzer."""

from src.nlp_analyzer import analyze_text, extract_keywords, generate_summary, identify_topics


def test_analyze_database_document():
    sample_text = (
        "Database normalization is a systematic process in relational database design "
        "used to minimize data redundancy and eliminate insertion, update, and deletion anomalies. "
        "First Normal Form requires atomic column values without repeating groups. "
        "Second Normal Form removes partial dependencies on a composite primary key. "
        "Third Normal Form ensures non-key attributes depend only on the primary key. "
        "In contrast, NoSQL databases such as MongoDB store flexible JSON-like documents "
        "with embedded arrays for keywords and fast index queries."
    )

    result = analyze_text(sample_text, file_name="db_normalization_notes.pdf")

    assert result.status == "processed"
    assert len(result.summary) > 40
    assert "normalization" in result.summary.lower() or "mongodb" in result.summary.lower()
    assert len(result.keywords) >= 4
    assert any("normal" in kw or "database" in kw or "primary key" in kw for kw in result.keywords)
    assert "Databases & NoSQL" in result.topics


def test_analyze_low_text_document():
    result = analyze_text("   ", file_name="blank_scan.pdf")

    assert result.status == "low_text"
    assert result.keywords == []
    assert result.topics == ["Low Text / Scanned PDF"]
    assert "Not enough extractable text" in result.summary


def test_fallback_topics_for_niche_subject():
    niche_text = (
        "Coral bleaching occurs when ocean temperatures rise and symbiotic algae leave coral polyps. "
        "Marine biologists monitor reef ecosystems across tropical waters to protect biodiversity. "
        "Restoring coral habitats requires reducing thermal stress and coastal pollution."
    )
    keywords = extract_keywords(niche_text, top_k=5)
    topics = identify_topics(niche_text, keywords=keywords, max_topics=3)

    assert len(keywords) > 0
    assert len(topics) >= 1
    assert any("Coral" in topic or "Marine" in topic or "Reef" in topic for topic in topics)


def test_generate_summary_preserves_order_and_limits():
    long_text = " ".join(
        [
            "Introduction to cloud computing explains on-demand virtual servers and storage.",
            "Cloud platforms reduce upfront hardware expenses for small teams.",
            "Containers package application dependencies consistently across environments.",
            "Automated monitoring detects failures early and restarts unhealthy services.",
            "Security policies enforce least-privilege access control across cloud resources.",
        ]
    )
    summary = generate_summary(long_text, max_sentences=2, max_chars=400)
    assert len(summary) <= 400
    assert summary.count(".") <= 3
