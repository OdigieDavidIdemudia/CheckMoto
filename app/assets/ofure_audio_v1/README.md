# Ofure Audio v1

`ofure_audio_v1_lr.json` is the shipped knock classifier. It is a logistic regression
over the 1024-d YAMNet embedding, with a checked-in SHA-256 manifest. It needs only
NumPy and the YAMNet ONNX model already used by the app.

The lab also keeps `ofure_audio_v1.joblib`, the stronger LightGBM model. It is not
loaded by the app because the LightGBM native runtime is not portable across the
deployment targets. The JSON model is the shippable variant; a missing or mismatched
file makes the audio result `unsure`, never a pass.

The model detects **knock-like sound only**. It does not identify a component, detect
misfire or prove an engine is healthy.

Do not add training clips, embeddings, or benchmark datasets to this directory.
