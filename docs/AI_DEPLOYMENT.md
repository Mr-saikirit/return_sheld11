# AI and Model Deployment

## Implemented backend capabilities

- The active API model is the Random Forest artifact
  `models/return_fraud_model_v1_1_0.joblib`. The service loads it from a path
  derived from the source file, caches it in memory, and checks its feature
  names, feature count, and suspicious class.
- Its 14 input features are defined in
  `backend/app/ml/feature_engineering.py`. Model metadata records feature
  schema version 1.0.0, Python 3.10, and scikit-learn 1.7.2.
- Risk evaluation combines the existing rules and model prediction.
- Evidence intelligence is implemented with OpenCV for image quality,
  perceptual-hash duplicate checks, product-image comparison, and damage
  heuristics. It runs synchronously during evidence upload/analysis.
- Product-reference images may be loaded from local paths or remote HTTP(S)
  URLs; production reference URLs must be controlled and trusted.

## Compatibility and operational limits

- `scikit-learn==1.7.2` is pinned; `joblib`, `pandas`, and
  `opencv-python-headless`, and Pillow (used by the image-analysis tests) are
  declared in `backend/requirements.txt`.
- The existing Docker image uses Python 3.11. The model metadata was generated
  with Python 3.10, so prediction still needs a clean Python 3.11 deployment
  verification.
- The local API took about 16 seconds to load the model at startup. The
  artifact is about 223 KB. No cloud memory, concurrent-inference, CPU, or
  end-to-end latency benchmark has been run.
- If the model cannot load, startup logs the failure and `/ready` returns 503;
  risk requests have a logged rule-based fallback path. This fallback is
  visible in application logs and is not reported as full AI readiness.
- The metadata says the training data is synthetic. Its reported test metrics
  do not establish production fraud-detection performance and should not be
  presented as a validated real-world accuracy claim.

## Not present in this repository

The codebase does not include NLP return-explanation inference, an LLM
provider client, generative investigation summaries, or a controlled
investigation agent/tool runtime. No LLM API key or provider/model setting is
supported by the backend. Those capabilities were listed in the supplied
project overview but cannot be verified or enabled by deployment configuration
alone; adding them would be feature development beyond this deployment task.

The API does not load the separate training/notebook or mobile model artifacts
as its production Random Forest model.
