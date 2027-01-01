# Conveyor crossing model card

## Intended use

Identify generated cartons, blue transport totes and drums on a fixed, right-moving belt under controlled synthetic conditions. A fourth class represents other cargo such as a protective pad. This demo is unsuitable for camera surveillance, real shipment accounting, safety decisions, biometrics or identifying people.

## Provenance and license

The weights are trained locally using this project’s original shape renderer. The source, generated media and generated classifier are offered under the repository MIT license. No downloaded model, real camera input, personal footage, commercial logo or third-party dataset is included. Every rendered label and bar pattern is procedural. The recorded model SHA-256 is `8a265e4fa43476e0e97d053ecf7d54f58ea47339c98f143d3f915c83cc59a01d`. A different OpenCV build can serialize equivalent weights differently.

[OpenCV](https://opencv.org/license/) retains its Apache 2.0 license for this version. Check [the package’s included components](https://pypi.org/project/opencv-python-headless/) and [FFmpeg licensing](https://ffmpeg.org/legal.html) separately when choosing or redistributing a build. The source archive does not bundle either binary.

## Procedure

- Training includes 150 crops per class with disjoint seeds, brightness variations, boundary jitter and blur.
- Features combine a 64 × 64 grayscale [HOG descriptor](https://docs.opencv.org/4.x/d5/d33/structcv_1_1HOGDescriptor.html), a normalized 12 × 4 hue/saturation histogram and aspect ratio. The model is a linear [OpenCV C-SVC](https://docs.opencv.org/4.x/d1/d2d/classcv_1_1ml_1_1SVM.html) with C = 1.
- Video inference starts with a clear calibration frame and uses foreground proposals in the belt region. A morphological close reconnects small gaps. For wide regions the pre-closing image must show a plausible separation. A solid occlusion cannot be split reliably by this method.
- A motion and overlap heuristic assigns each candidate at most once per frame. Each accepted track must pass the line, include observations on both sides and have at least five nearby votes. A label needs 70% agreement among nearby classifications. This is a voting threshold, not a calibrated confidence estimate.
- The measurement code receives the synthetic truth separately. The detector reads the decoded pixels, the calibrated dimensions and the model.

## Observations

The original three tuning recordings had 18 matched crossings out of 20. The gap correction brought that to 20 on the same inputs. A later diagnostic on new seeds yielded 13 of 15 with zero extra crossings. Two cartons appeared as one continuous region. Both went uncounted.

The same rendering system produced all clips. Near-identical adjacent frames are correlated. Do not interpret sample-level scores as evidence of general warehouse accuracy. Lighting outside this range, a moving camera, scale changes, a busy calibration frame, a reversed belt or severe occlusion can invalidate the detector.
