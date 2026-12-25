# Known limitations

- This is a research prototype for human review. The supplied rules are
  drafts and the vocabulary needs qualified review. No active rules means
  that no compliance finding is available.
- The status matcher uses Hindi and English patterns and sentence context.
  It can miss OCR-corrupted words, split lines, quotations, multi-party
  rulings and decisions outside its vocabulary. Review unresolved cases
  against the original PDF.
- A source citation identifies text on the OCR page. OCR can misread the
  original, and an authentic quote can be used in the wrong context.
- The extractor's legacy confidence field records a binary check for usable
  evidence with no review flag. It is not a calibrated probability.
- The default extractor uses deterministic patterns. A model client and a
  dense embedder require explicit injection. No external model is invoked
  by the current evaluation.
- Six synthetic PDFs and a single bilingual pair are suitable for regression
  testing. They provide no estimate of deployment accuracy.
- Use synthetic or authorized, appropriately de-identified files. Review
  authentication, storage, masking, access controls and retention before
  handling any sensitive material. Keep raw reports private.
