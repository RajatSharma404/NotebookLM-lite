import json

from sqlalchemy.orm import Session

from core.ingest.pipeline import IngestionPipeline
from core.models import (
    ChatThread,
    CitationRef,
    Message,
    Note,
    Notebook,
    StudioArtifact,
)
from core.schemas import NotebookResponse, SampleNotebookInfo

AVAILABLE_SAMPLES = [
    SampleNotebookInfo(
        id="biology-dna",
        title="Biology 101: Cellular Respiration & DNA",
        description="Explore how cells generate ATP energy and how genetic code is duplicated through DNA replication.",
        category="Life Sciences",
        icon="Dna",
        topics=["Glycolysis", "Krebs Cycle", "Oxidative Phosphorylation", "DNA Helicase", "Base Pairing"]
    ),
    SampleNotebookInfo(
        id="ai-transformers",
        title="AI Foundations: Attention & Neural Networks",
        description="Comprehensive breakdown of self-attention mechanisms, Transformer architectures, and LLM scaling laws.",
        category="Computer Science",
        icon="Cpu",
        topics=["Self-Attention", "Query-Key-Value", "Positional Encodings", "Multi-Head Attention", "Feed-Forward"]
    ),
    SampleNotebookInfo(
        id="world-history",
        title="World History: The Industrial Revolution",
        description="Detailed chronological analysis of technological shifts from steam power to urbanization (1760-1840).",
        category="Humanities",
        icon="Landmark",
        topics=["Steam Engine", "Textile Mechanization", "Factory System", "Urbanization", "Labor Movements"]
    )
]

BIOLOGY_SOURCE_TEXT = """# Cellular Respiration and Molecular Genetics Overview

## 1. Overview of Cellular Energy Production
Cellular respiration is the biochemical pathway through which eukaryotic organisms extract biochemical energy from nutrients (primarily glucose, C6H12O6) to synthesize adenosine triphosphate (ATP). The overall chemical equation governing aerobic cellular respiration is:

C6H12O6 + 6 O2 -> 6 CO2 + 6 H2O + approximately 30 to 32 ATP

The process takes place across four discrete metabolic phases:
1. Glycolysis (cytosol)
2. Pyruvate Oxidation / Link Reaction (mitochondrial matrix)
3. The Citric Acid Cycle / Krebs Cycle (mitochondrial matrix)
4. Oxidative Phosphorylation and Electron Transport Chain (inner mitochondrial membrane cristae)

## 2. Glycolysis and Substrate-Level Phosphorylation
Glycolysis occurs independently of oxygen in the cytoplasm. A single six-carbon glucose molecule is cleaved into two three-carbon pyruvate molecules through a sequence of ten enzymatic steps. Glycolysis yields a net surplus of 2 ATP (via substrate-level phosphorylation) and 2 NADH reducing equivalents. Key regulatory enzymes include hexokinase, phosphofructokinase-1 (PFK-1), and pyruvate kinase.

## 3. The Krebs Cycle (Citric Acid Cycle)
Upon entering the mitochondrial matrix, pyruvate is decarboxylated by the pyruvate dehydrogenase complex into acetyl-CoA, releasing one CO2 and producing one NADH per pyruvate. Acetyl-CoA subsequently condenses with oxaloacetate (4 carbons) to form citrate (6 carbons). Through one complete turn of the Krebs cycle, two CO2 molecules are released, generating 3 NADH, 1 FADH2, and 1 GTP (convertible to ATP). Because one glucose yields two pyruvates, the cycle turns twice per glucose input.

## 4. Oxidative Phosphorylation and ATP Synthase
Oxidative phosphorylation is responsible for generating the majority of cellular ATP (approximately 26 to 28 ATP per glucose). NADH and FADH2 donate high-energy electrons to Complexes I and II of the electron transport chain (ETC). As electrons travel down the gradient toward molecular oxygen (the terminal electron acceptor), protons (H+) are pumped across the inner mitochondrial membrane into the intermembrane space, establishing an electrochemical proton-motive force (PMF). Protons flow back into the matrix through ATP Synthase (Complex V), which acts as a molecular turbine, phosphorylating ADP and inorganic phosphate into ATP.

## 5. DNA Structure and Semi-Conservative Replication
Deoxyribonucleic acid (DNA) stores hereditary biological instructions inside double-helical polymers composed of nucleotide subunits: adenine (A), thymine (T), guanine (G), and cytosine (C). Under Chargaff's rules of complementary base pairing:
- Adenine pairs strictly with Thymine through two hydrogen bonds (A = T).
- Guanine pairs strictly with Cytosine through three hydrogen bonds (G = C).

Replication begins at origins of replication where DNA Helicase unwinds the double helix, creating a replication fork. Single-Stranded Binding Proteins (SSBs) prevent premature re-annealing. Topoisomerase relieves torsional strain upstream of the fork.

DNA Polymerase III synthesizes the daughter strand in the 5' to 3' direction. On the leading strand, synthesis is continuous. On the lagging strand, synthesis occurs discontinuously in short segments called Okazaki fragments, which are subsequently sealed by DNA Ligase after RNA primers are excised by DNA Polymerase I.
"""

AI_SOURCE_TEXT = """# Architectural Principles of Modern Transformer Models

## 1. The Bottleneck of Recurrent Neural Networks
Prior to 2017, sequence modeling tasks in natural language processing (NLP) relied predominantly on Recurrent Neural Networks (RNNs) and Long Short-Term Memory networks (LSTMs). These architectures suffer from an inherent sequential computational bottleneck: hidden state h_t strictly depends on prior hidden state h_{t-1}. This sequential recurrence prohibits parallelization across tokens on modern GPU accelerator clusters and leads to vanishing gradients over extended context horizons.

## 2. Scaled Dot-Product Attention
The Transformer architecture, introduced by Vaswani et al. in "Attention Is All You Need" (2017), completely eliminates recurrent loops in favor of attention mechanisms. The core mathematical primitive is Scaled Dot-Product Attention:

Attention(Q, K, V) = softmax((Q * K^T) / sqrt(d_k)) * V

Where:
- Q (Queries) is the matrix of representations querying the context (dimension d_k).
- K (Keys) represents the context keys matched against the query.
- V (Values) contains the token values aggregated according to computed attention weights.
- The scaling factor 1 / sqrt(d_k) prevents the dot products from growing excessively large for high dimensions, which would otherwise push the softmax function into regions with vanishingly small gradients.

## 3. Multi-Head Attention Mechanism
Rather than computing a single attention distribution, Multi-Head Attention linearly projects queries, keys, and values h times with independently learned projection matrices:

MultiHead(Q, K, V) = Concat(head_1, ..., head_h) * W^O
where head_i = Attention(Q * W_i^Q, K * W_i^K, V * W_i^V)

Multi-head attention permits the network to jointly attend to information from distinct representation subspaces at distinct sequence positions simultaneously—such as syntactic agreements, coreference chains, and semantic topic groupings.

## 4. Positional Encodings and Residual Connections
Because the self-attention operation is permutation-invariant (treating inputs as an unordered set), explicit positional encodings must be injected into input token embeddings. Early models used fixed sinusoidal functions, whereas contemporary architectures utilize learned or relative rotary positional embeddings (RoPE).

Each sub-layer (multi-head attention and position-wise feed-forward networks) is wrapped with a residual skip connection and layer normalization:
Output = LayerNorm(x + SubLayer(x))
"""

HISTORY_SOURCE_TEXT = """# The First Industrial Revolution (1760-1840): Mechanization and Society

## 1. The Catalysts of Industrial Transformation
The Industrial Revolution was the transition from agrarian, handicraft economies to ones dominated by mechanized manufacturing and machine production. Originating in Great Britain during the mid-18th century, the transformation was stimulated by abundant deposits of coal and iron ore, stable institutional property rights, colonial trade networks, and capital accumulation.

## 2. Mechanization of the Textile Industry
The British cotton textile industry was the vanguard of mechanization:
- 1733: John Kay patented the Flying Shuttle, doubling weaver productivity.
- 1764: James Hargreaves invented the Spinning Jenny, enabling one worker to spin multiple spools of yarn simultaneously.
- 1769: Richard Arkwright developed the Water Frame, which used waterwheels to spin strong cotton threads, precipitating the establishment of the modern factory system.
- 1779: Samuel Crompton combined the best features of both inventions into the Spinning Mule.

## 3. The Steam Engine and Energy Revolution
While early factories were tethered to running rivers for waterpower, the development of the commercial steam engine liberated industrial location:
- Thomas Newcomen (1712) developed the first practical atmospheric steam engine to pump water from deep coal mines.
- James Watt (1769-1776), backed by industrialist Matthew Boulton, radically improved Newcomen's engine by inventing the separate condenser. This cut fuel consumption by over 75% and enabled rotary motion suitable for powering factory machinery, blast furnaces, and later steam locomotives.

## 4. Socio-Economic Consequences and Urbanization
The shift from cottage industries to centralized factory production sparked massive domestic migration:
- Cities such as Manchester, Birmingham, and Leeds expanded at unprecedented rates.
- Workers faced 12- to 16-hour workdays under perilous conditions with widespread child labor.
- In response, early labor organizing arose, including the Luddite movement (1811-1816) protesting technological displacement, followed by the Factory Acts of 1833 which mandated minimum working ages and safety regulations.
"""


def create_sample_notebook(sample_id: str, db: Session) -> NotebookResponse:
    """
    Creates and populates a complete, rich starter notebook with sources,
    pre-indexed chunks, sample notes, studio artifacts, and grounded Q&A threads.
    """
    if sample_id == "biology-dna":
        title = "Biology 101: Cellular Respiration & DNA"
        source_title = "Cellular Respiration & DNA Replication"
        source_text = BIOLOGY_SOURCE_TEXT
        notes_data = [
            ("ATP Yield Summary", "- Glycolysis: 2 ATP (net) + 2 NADH\n- Krebs Cycle: 2 ATP/GTP + 6 NADH + 2 FADH2\n- Oxidative Phosphorylation: ~26-28 ATP\n- Total: ~30-32 ATP per glucose molecule."),
            ("Key Replication Enzymes", "1. Helicase: Unwinds DNA double helix\n2. Single-Stranded Binding Proteins (SSB): Stabilize unwound strands\n3. Topoisomerase: Relieves torsional strain\n4. DNA Polymerase III: Primary 5'->3' synthesis\n5. Ligase: Seals Okazaki fragments on lagging strand")
        ]
        artifacts_list = [
            {
                "type": "study_guide",
                "title": "Study Guide: Cellular Respiration & DNA Synthesis",
                "content_markdown": """# Study Guide: Cellular Respiration & Molecular Genetics

## Core Concepts
- **Cellular Respiration Equation**: $C_6H_{12}O_6 + 6 O_2 \\rightarrow 6 CO_2 + 6 H_2O + 30-32\\text{ ATP}$
- **Semi-Conservative Replication**: Each daughter DNA molecule retains one parent strand and one newly synthesized strand.
- **Chargaff's Rules**: Adenine pairs with Thymine (2 hydrogen bonds); Guanine pairs with Cytosine (3 hydrogen bonds).

## Practice Quiz
1. **What is the terminal electron acceptor in aerobic respiration?**
   - *Answer:* Molecular oxygen ($O_2$), which is reduced to water ($H_2O$).
2. **Why does the lagging strand require discontinuous synthesis?**
   - *Answer:* DNA Polymerase III can only synthesize in the 5' to 3' direction. As the replication fork opens, the lagging strand template runs 5' to 3', requiring backward synthesis in Okazaki fragments.
""",
                "content_json": None
            },
            {
                "type": "flashcards",
                "title": "Active Recall: Bioenergetics & DNA Deck",
                "content_markdown": "# Study Flashcards: Bioenergetics & DNA Deck\n\nHigh-yield active recall flashcard deck.",
                "content_json": json.dumps([
                    {
                        "id": "bio_fc_1",
                        "front": "What is the net ATP yield produced solely during glycolysis?",
                        "back": "Glycolysis yields a net surplus of 2 ATP (via substrate-level phosphorylation) and 2 NADH per glucose molecule.",
                        "tag": "Glycolysis",
                        "source_citation": "Cellular Respiration Overview, Section 2"
                    },
                    {
                        "id": "bio_fc_2",
                        "front": "What role does ATP Synthase play in oxidative phosphorylation?",
                        "back": "ATP Synthase operates as a molecular rotary turbine, utilizing the electrochemical proton gradient across the inner mitochondrial membrane to phosphorylate ADP into ATP.",
                        "tag": "Bioenergetics",
                        "source_citation": "Cellular Respiration Overview, Section 4"
                    },
                    {
                        "id": "bio_fc_3",
                        "front": "What are Chargaff's rules regarding DNA base pairing?",
                        "back": "Adenine pairs strictly with Thymine via two hydrogen bonds (A = T), and Guanine pairs strictly with Cytosine via three hydrogen bonds (G = C).",
                        "tag": "Genetics",
                        "source_citation": "Cellular Respiration Overview, Section 5"
                    },
                    {
                        "id": "bio_fc_4",
                        "front": "Why is the lagging strand synthesized in Okazaki fragments instead of continuously?",
                        "back": "DNA Polymerase III can only synthesize in the 5' to 3' direction. As the replication fork opens, the lagging strand template runs 5' to 3', requiring discontinuous backward synthesis.",
                        "tag": "Replication",
                        "source_citation": "Cellular Respiration Overview, Section 5"
                    },
                    {
                        "id": "bio_fc_5",
                        "front": "What enzyme relieves upstream torsional strain during DNA unwinding?",
                        "back": "Topoisomerase relieves torsional twisting strain upstream of the replication fork as DNA Helicase unwinds the double helix.",
                        "tag": "Enzymology",
                        "source_citation": "Cellular Respiration Overview, Section 5"
                    }
                ])
            },
            {
                "type": "quiz",
                "title": "Practice Quiz: Cellular Respiration Assessment",
                "content_markdown": "# Practice Quiz: Cellular Respiration\n\nInteractive comprehension assessment.",
                "content_json": json.dumps([
                    {
                        "id": "bio_q_1",
                        "question": "Which molecule acts as the terminal electron acceptor in aerobic cellular respiration?",
                        "options": [
                            "NAD+",
                            "Molecular Oxygen (O2)",
                            "Pyruvate",
                            "Carbon Dioxide (CO2)"
                        ],
                        "correct_index": 1,
                        "explanation": "In oxidative phosphorylation, electrons travel down the electron transport chain to molecular oxygen, reducing it to water.",
                        "source_quote": "As electrons travel down the gradient toward molecular oxygen (the terminal electron acceptor), protons (H+) are pumped..."
                    },
                    {
                        "id": "bio_q_2",
                        "question": "How many hydrogen bonds form between Guanine and Cytosine in double-stranded DNA?",
                        "options": [
                            "1 hydrogen bond",
                            "2 hydrogen bonds",
                            "3 hydrogen bonds",
                            "4 ionic bonds"
                        ],
                        "correct_index": 2,
                        "explanation": "Under Chargaff's base pairing rules, G-C pairs are stabilized by three hydrogen bonds, while A-T pairs have two.",
                        "source_quote": "Guanine pairs strictly with Cytosine through three hydrogen bonds (G = C)."
                    },
                    {
                        "id": "bio_q_3",
                        "question": "Which enzyme seals Okazaki fragments on the lagging strand during DNA replication?",
                        "options": [
                            "DNA Helicase",
                            "DNA Ligase",
                            "RNA Primase",
                            "Topoisomerase"
                        ],
                        "correct_index": 1,
                        "explanation": "DNA Ligase catalyzes the formation of phosphodiester bonds, sealing the nicks between Okazaki fragments after RNA primers are excised.",
                        "source_quote": "...discontinuously in short segments called Okazaki fragments, which are subsequently sealed by DNA Ligase..."
                    }
                ])
            }
        ]
        sample_q = "How does oxidative phosphorylation generate ATP from NADH and FADH2?"
        sample_a = (
            "Oxidative phosphorylation generates the majority of cellular ATP (~26 to 28 ATP) through the "
            "cooperation of the electron transport chain (ETC) and ATP Synthase [1]. NADH and FADH2 donate "
            "high-energy electrons to Complexes I and II. As electrons move down the chain toward molecular "
            "oxygen, protons (H+) are pumped across the inner mitochondrial membrane into the intermembrane space [1]. "
            "This creates an electrochemical proton-motive force (PMF). Protons flow back into the mitochondrial matrix "
            "through ATP Synthase, which acts as a rotary turbine to phosphorylate ADP into ATP [1]."
        )
    elif sample_id == "ai-transformers":
        title = "AI Foundations: Attention & Neural Networks"
        source_title = "Attention Mechanisms & Transformer Architectures"
        source_text = AI_SOURCE_TEXT
        notes_data = [
            ("Scaled Dot-Product Equation", "Attention(Q, K, V) = softmax((Q * K^T) / sqrt(d_k)) * V\n\nThe 1/sqrt(d_k) factor prevents softmax gradient saturation for high dimensions."),
            ("Why Multi-Head Attention?", "Permits the network to attend to multiple representation subspaces simultaneously (e.g., syntax, coreference, long-range context) rather than averaging everything into a single distribution.")
        ]
        artifacts_list = [
            {
                "type": "briefing_doc",
                "title": "Executive Briefing: Transformer Architectures",
                "content_markdown": """# Executive Briefing: The Transformer Paradigm

## Core Finding
The Transformer architecture superseded Recurrent Neural Networks by eliminating sequential recurrence, unlocking massive parallel training on modern GPU clusters.

## Key Technical Components
- **Scaled Dot-Product Attention**: Mathematically projects similarity between queries and keys to aggregate relevant value vectors.
- **Rotary / Positional Encodings**: Resolves the permutation invariance of self-attention by injecting sequence coordinate information.
- **Skip Connections & LayerNorm**: Enables training networks hundreds of layers deep without vanishing gradients.
""",
                "content_json": None
            },
            {
                "type": "flashcards",
                "title": "Active Recall: Transformer Principles Deck",
                "content_markdown": "# Study Flashcards: Transformer Principles\n\nHigh-yield active recall flashcard deck.",
                "content_json": json.dumps([
                    {
                        "id": "ai_fc_1",
                        "front": "What is the primary formula for Scaled Dot-Product Attention?",
                        "back": "Attention(Q, K, V) = softmax((Q * K^T) / sqrt(d_k)) * V",
                        "tag": "Attention",
                        "source_citation": "Transformer Architectures, Section 2"
                    },
                    {
                        "id": "ai_fc_2",
                        "front": "Why is the scaling factor 1 / sqrt(d_k) crucial in self-attention?",
                        "back": "It prevents the dot products from growing excessively large in high dimensions, which would push the softmax into regions with vanishingly small gradients.",
                        "tag": "Math",
                        "source_citation": "Transformer Architectures, Section 2"
                    },
                    {
                        "id": "ai_fc_3",
                        "front": "Why do Transformers require positional encodings?",
                        "back": "Because the self-attention operation is permutation-invariant (treats inputs as an unordered set), sequence coordinate information must be explicitly added.",
                        "tag": "Architecture",
                        "source_citation": "Transformer Architectures, Section 4"
                    }
                ])
            },
            {
                "type": "quiz",
                "title": "Practice Quiz: Attention & Transformers",
                "content_markdown": "# Practice Quiz: Transformers\n\nInteractive comprehension assessment.",
                "content_json": json.dumps([
                    {
                        "id": "ai_q_1",
                        "question": "What primary limitation of RNNs does the Transformer architecture solve?",
                        "options": [
                            "Excessive parameter count in dense layers",
                            "Sequential computation bottleneck prohibiting parallelization across tokens",
                            "Inability to handle vocabulary sizes greater than 10,000",
                            "Over-reliance on positional encodings"
                        ],
                        "correct_index": 1,
                        "explanation": "RNNs require computing state h_t sequentially from h_{t-1}, preventing GPU parallelization. Transformers eliminate recurrence in favor of parallel self-attention.",
                        "source_quote": "These architectures suffer from an inherent sequential computational bottleneck: hidden state h_t strictly depends on prior hidden state h_{t-1}."
                    },
                    {
                        "id": "ai_q_2",
                        "question": "In Scaled Dot-Product Attention, what does the query matrix Q interact with to compute attention weights?",
                        "options": [
                            "Values matrix V",
                            "Keys matrix K transposed",
                            "Residual skip connection",
                            "LayerNorm output"
                        ],
                        "correct_index": 1,
                        "explanation": "Attention weights are computed by taking the dot product of Q with K^T, scaled by 1/sqrt(d_k), followed by softmax.",
                        "source_quote": "Attention(Q, K, V) = softmax((Q * K^T) / sqrt(d_k)) * V"
                    }
                ])
            }
        ]
        sample_q = "Why did Transformers replace Recurrent Neural Networks (RNNs) for sequence modeling?"
        sample_a = (
            "Transformers replaced RNNs primarily because RNNs possess an inherent sequential computational bottleneck: "
            "computing hidden state h_t requires the previous state h_{t-1} [1]. This recurrence prevents parallel "
            "training across tokens on GPU clusters. In contrast, the Transformer uses Scaled Dot-Product Attention to "
            "process all sequence tokens in parallel [1], while avoiding vanishing gradients over extended context windows."
        )
    else:  # world-history
        title = "World History: The Industrial Revolution"
        source_title = "The First Industrial Revolution (1760-1840)"
        source_text = HISTORY_SOURCE_TEXT
        notes_data = [
            ("Timeline of British Inventions", "- 1733: Flying Shuttle (John Kay)\n- 1764: Spinning Jenny (James Hargreaves)\n- 1769: Water Frame (Richard Arkwright)\n- 1776: Commercial Watt Steam Engine"),
            ("Socioeconomic Shifts", "Centralization of labor into factories led to rapid urbanization in Manchester and Leeds, triggering the Factory Acts of 1833.")
        ]
        artifacts_list = [
            {
                "type": "timeline",
                "title": "Chronology of the First Industrial Revolution",
                "content_markdown": """# Chronology of Key Industrial Breakthroughs

- **1712**: Thomas Newcomen builds first atmospheric steam engine for mine drainage.
- **1733**: John Kay patents Flying Shuttle.
- **1764**: James Hargreaves invents Spinning Jenny.
- **1769**: Richard Arkwright develops Water Frame; James Watt patents separate condenser steam engine.
- **1779**: Samuel Crompton develops Spinning Mule.
- **1811-1816**: Luddite movement protests textile automation.
- **1833**: British Factory Act establishes child labor safety limits.
""",
                "content_json": None
            },
            {
                "type": "flashcards",
                "title": "Active Recall: Industrial Inventions Deck",
                "content_markdown": "# Study Flashcards: Industrial Era Inventions\n\nHigh-yield active recall flashcard deck.",
                "content_json": json.dumps([
                    {
                        "id": "hist_fc_1",
                        "front": "What key improvement did James Watt make to the steam engine?",
                        "back": "Watt added the separate condenser, cutting fuel consumption by over 75% and enabling rotary motion to power factory machinery.",
                        "tag": "Inventions",
                        "source_citation": "Industrial Revolution Overview, Section 3"
                    },
                    {
                        "id": "hist_fc_2",
                        "front": "What was the significance of Richard Arkwright's 1769 Water Frame?",
                        "back": "It used waterwheels to spin strong cotton threads and required centralized factory housing, marking the transition to the modern factory system.",
                        "tag": "Textiles",
                        "source_citation": "Industrial Revolution Overview, Section 2"
                    }
                ])
            }
        ]
        sample_q = "How did James Watt's improvements to the steam engine revolutionize factory production?"
        sample_a = (
            "While earlier engines like Thomas Newcomen's were limited to pumping water from mines, James Watt's "
            "invention of the separate condenser cut fuel consumption by over 75% [1]. Crucially, Watt developed "
            "rotary motion mechanisms that allowed steam power to drive factory machinery directly [1]. This liberated "
            "factories from having to locate alongside fast-flowing rivers for waterwheels."
        )

    # 1. Create Notebook
    notebook = Notebook(title=title)
    db.add(notebook)
    db.commit()
    db.refresh(notebook)

    # 2. Ingest Source (chunks & indexes into FTS5 + Chroma)
    source = IngestionPipeline.process_pasted_text(
        notebook_id=notebook.id,
        title=source_title,
        content=source_text,
        db=db
    )

    # 3. Create Sample Notes
    for n_title, n_content in notes_data:
        note = Note(
            notebook_id=notebook.id,
            title=n_title,
            content=n_content
        )
        db.add(note)

    # 4. Create Studio Artifacts
    for art_info in artifacts_list:
        artifact = StudioArtifact(
            notebook_id=notebook.id,
            artifact_type=art_info["type"],
            title=art_info["title"],
            content_json=art_info.get("content_json"),
            content_markdown=art_info["content_markdown"],
            chunks_total=len(source.chunks),
            chunks_used=len(source.chunks),
            sources_used=1
        )
        db.add(artifact)

    # 5. Create Sample Chat Thread with Grounded Citations
    thread = ChatThread(
        notebook_id=notebook.id,
        title="Key Conceptual Inquiry"
    )
    db.add(thread)
    db.flush()

    user_msg = Message(
        thread_id=thread.id,
        role="user",
        content=sample_q
    )
    db.add(user_msg)
    db.flush()

    asst_msg = Message(
        thread_id=thread.id,
        role="assistant",
        content=sample_a
    )
    db.add(asst_msg)
    db.flush()

    # Link citation to the first chunk
    first_chunk = source.chunks[0] if source.chunks else None
    cit_ref = CitationRef(
        message_id=asst_msg.id,
        citation_index=1,
        chunk_id=first_chunk.id if first_chunk else None,
        source_id=source.id,
        source_title=source.filename.replace(".txt", ""),
        page_number=1,
        snippet=first_chunk.content[:200] if first_chunk else "Sample source text",
        snippet_char_start=0,
        snippet_char_end=200,
        verification_status="supported",
        verification_score=1.0
    )
    db.add(cit_ref)

    db.commit()

    return NotebookResponse(
        id=notebook.id,
        title=notebook.title,
        created_at=notebook.created_at,
        updated_at=notebook.updated_at,
        source_count=1,
        note_count=len(notes_data)
    )
