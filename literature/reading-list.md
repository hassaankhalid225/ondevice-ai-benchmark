# Reading List

Status: `to-read` → `skimmed` → `read` (note written) → `cited`.
Relevance: ★★★ core / ★★ supporting / ★ background.

## Seed list & Core Benchmarking
| Key | Paper (short) | Theme | Rel. | Status |
|---|---|---|---|---|
| ignatov2018ai | AI Benchmark: DNNs on Android | mobile inference benchmarking | ★★★ | read |
| ignatov2019ai | AI Benchmark 2019 | mobile inference benchmarking | ★★★ | read |
| reddi2022mlperfmobile | MLPerf Mobile | benchmark methodology | ★★★ | read (note) |
| reddi2020mlperf | MLPerf Inference | benchmark methodology | ★★ | read |
| almeida2021smart | Smart at what cost? (DNNs in the wild) | on-device DNN deployment in real apps | ★★★ | read (note) |
| biornhansen2018survey | Cross-platform mobile dev survey | cross-platform frameworks | ★★★ | read |
| biornhansen2020empirical | Empirical investigation of overhead | cross-platform frameworks | ★★★ | read (note) |
| willocx2016comparing | Comparing mobile dev strategies | cross-platform performance | ★★★ | read |
| delia2015performance | Performance eval of cross-platform | cross-platform performance | ★★ | read |
| ciman2017empirical | Energy consumption cross-platform | mobile energy / cross-platform | ★★★ | read (note) |
| zhang2022comprehensive | Comprehensive benchmark of DL libraries | mobile DL library fragmentation | ★★★ | read (note) |
| xu2019first | First look at DL apps on smartphones | production mobile DL deployment | ★★★ | read (note) |
| lane2015early | Early resource characterization | edge deep learning resources | ★★ | read |
| lane2016deepx | DeepX low-power inference accelerator | mobile DNN acceleration | ★★ | read |
| banbury2021benchmarking | Benchmarking TinyML systems | edge benchmarking challenges | ★★ | read |
| georges2007statistically | Statistically rigorous Java eval | benchmarking methodology | ★★★ | read |
| barrett2017virtual | Virtual machine warmup blows hot/cold | VM warmup & benchmarking | ★★★ | read |
| wu2019machine | Machine learning at Facebook co-design | industry mobile DL deployment | ★★ | read |
| luo2020comparison | Comparison of AI models & frameworks | mobile AI benchmarking | ★★ | read |
| howard2019searching | MobileNetV3 | model | ★ | read |
| tan2020efficientdet | EfficientDet | model | ★ | read |
| sun2020mobilebert | MobileBERT | model | ★ | read |
| jacob2018quantization | Integer-only quantization | INT8 | ★★ | read |
| cliff1993dominance | Cliff's delta | statistics | ★ | read |
| holm1979simple | Holm correction | statistics | ★ | read |

## Gaps to fill (search queries)
1. `Flutter performance evaluation` / `Flutter vs native performance` / `Flutter React Native energy consumption` (addressed by Biørn-Hansen 2020, Willocx 2016, Delia 2015)
2. `cross-platform mobile framework performance comparison empirical` (addressed by Biørn-Hansen 2018, 2020)
3. `on-device deep learning inference latency smartphone benchmark` (addressed by Zhang 2022, Reddi 2022, Ignatov 2018/2019)
4. `TensorFlow Lite NNAPI GPU delegate performance evaluation` (addressed by Zhang 2022, Luo 2020)
5. `mobile deep learning frameworks comparison energy` (addressed by Almeida 2021, Ciman 2017)
6. `performance benchmarking methodology rigorous statistics` (addressed by Georges 2007, Barrett 2017)
7. `energy measurement Android battery charge counter accuracy` (addressed by Almeida 2021)
8. `Dart FFI overhead` / `language interoperability overhead mobile` (addressed by ADR-0006)

## Synthesis Themes for Related Work
- **Theme A: Mobile Deep Learning Benchmarks & Acceleration:** AI Benchmark (Ignatov), MLPerf Mobile (Reddi), DL Library Benchmark (Zhang), Edge characterization (Lane, Xu).
- **Theme B: Cross-Platform Mobile Performance & Energy:** Empirical studies of Flutter, React Native, and native runtimes (Biørn-Hansen, Willocx, Delia, Ciman).
- **Theme C: Language Boundary & Interoperability:** Managed runtimes, JNI/FFI transitions, and stage decomposition (Georges, Barrett, ADR-0006).
- **Theme D: Methodological Rigor & Non-Parametric Statistics:** Pitfalls of naive means, thermal confounding, session-level independence (Georges, Barrett, Cliff, Holm).

---

## Phase 2: Self-adaptive extension (added 2026-11-22)
Every entry below has a DOI verified against Crossref on 2026-11-22 (`literature/references.bib`).
`TODO-verify` in the BibTeX = one field (subtitle, volume or given name) not yet seen on the publisher page.
Relevance notes come from title and venue; confirm against the abstract before citing specific claims.

### Must read (recommended by the co-author)
| Key | Paper (short) | Theme | Rel. | Status |
|---|---|---|---|---|
| camara2026uncertainty | Uncertainty Interaction in Software-Intensive Systems: A Community Roadmap (ACM TAAS, in press 2026) | uncertainty interaction, SAS | ★★★ | **abstract only** (full text embargoed on White Rose; ask the co-author for the accepted manuscript). Its open sources were read in full 2026-12-02: see `notes/camara2026-uncertainty-interaction.md` |
| li2024generative | Generative AI for Self-Adaptive Systems: State of the Art and Research Roadmap (ACM TAAS 19(3), 2024) | SAS roadmap | ★★ | **to-read** (open on arXiv: 2512.04680) |
| camara2022addressing | Addressing the Uncertainty Interaction Problem (MODELS 2022), open-access precursor of the roadmap | uncertainty interaction | ★★★ | read (full accepted version, 2026-12-02; author to re-read; note in `notes/camara2022addressing.md`) |
| camara2026unison | UNISON: Uncertainty Interaction in Software-intensive Systems (NII Shonan Meeting Report No. 232, 2026), the seminar the roadmap reports on | uncertainty interaction | ★★★ | read (full text, 2026-12-02; note in `notes/camara2026-uncertainty-interaction.md`) |
| — (not in bib) | Cámara et al., The uncertainty interaction problem in self-adaptive systems (SoSyM 21(4), 2022, DOI 10.1007/s10270-022-01037-6, Crossref-checked) | uncertainty interaction | ★★ | to-read (not read; add to bib only after reading) |

### Candidate related work
| Key | Paper (short) | Theme | Rel. | Status |
|---|---|---|---|---|
| taylor2018adaptive | Adaptive DL model selection on embedded systems (LCTES 2018) | runtime configuration selection | ★★★ | to-read |
| fang2018nestdnn | NestDNN (MobiCom 2018) | resource-aware adaptive on-device DL | ★★ | to-read (TODO-verify) |
| jeong2022band | Band: multi-DNN inference on heterogeneous mobile processors (MobiSys 2022) | processor/delegate selection | ★★★ | to-read (TODO-verify) |
| xu2022litereconfig | LiteReconfig (EuroSys 2022) | runtime reconfiguration on mobile GPUs | ★★★ | to-read (TODO-verify) |
| kephart2003vision | The Vision of Autonomic Computing (IEEE Computer 2003) | MAPE-K origin | ★★ | to-read |
| weyns2020introduction | An Introduction to Self-adaptive Systems (Wiley 2020) | SAS textbook | ★★ | to-read |
| esfahani2013uncertainty | Uncertainty in Self-Adaptive Software Systems (SEfSAS II, 2013) | uncertainty sources | ★★ | to-read (TODO-verify) |
| mahdavihezavehi2017classification | Classification framework of uncertainty in SAS (2017) | uncertainty taxonomy | ★★ | to-read (TODO-verify) |
| page1954continuous | Continuous Inspection Schemes (Biometrika 1954) | CUSUM / change detection | ★★ | to-read |
| decan2021what | Package dependencies and semantic versioning (TSE 2021) | dependency drift | ★★ | to-read |
| raemaekers2017semantic | Breaking changes in the Maven repository (JSS 2017) | dependency drift | ★★ | to-read (TODO-verify) |
| dinucci2017software | Software-based energy profiling of Android apps (SANER 2017) | energy measurement validity | ★★ | to-read |
| hoque2015modeling | Modeling, profiling and debugging mobile energy (CSUR 2015) | energy measurement | ★★ | to-read |

### Seen but not added to the .bib
- Vaidhyanathan et al., "Mitigating Uncertainty Interactions in GenAI-based Adaptive Systems", arXiv:2610.08881 (2026). The arXiv comment says ACSOS 2026; the DOI is not verified. Read it before deciding.

### Gaps still open (search queries)
1. Performance regressions caused by dependency updates. No peer-reviewed study found yet; Decan & Mens and Raemaekers et al. cover functional/API breakage only.
2. The original Page-Hinkley reference (Hinkley 1970/1971) and its use for concept drift: verify before citing.
3. AsyMo and other asymmetric-core mobile inference schedulers (not searched).
4. Accuracy of Android `CURRENT_NOW` / charge counter compared with external monitors.
