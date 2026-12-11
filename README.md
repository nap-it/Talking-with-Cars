# Talking with Cars

Application and study materials for *Talking with Cars: Situational Companionship in Pedestrian–Autonomous Vehicle Interaction*.

Talking with Cars lets a pedestrian wearing a Microsoft HoloLens 2 ask an approaching autonomous vehicle to stop and see its response. The headset warns the pedestrian that a vehicle is approaching, streams their speech to a recognition service, and shows when the vehicle yields. The vehicle receives the stop request over V2X and keeps control of the maneuver: it decides whether it can yield.

We evaluated the interaction in an outdoor study with 20 participants and a physical autonomous vehicle at the Aveiro Tech City Living Lab, in three within-participant conditions: No AR, AR (approach warning), and Voice (approach warning, spoken stop request, and yielding acknowledgment).

**Demonstration video:** <https://youtu.be/8pRecHDAjEU>

## Contents

| Path | Contents |
| --- | --- |
| [`hololens-app/`](hololens-app/README.md) | Unity 2022.3 project of the HoloLens 2 application (MRTK3, OpenXR): MQTT interface, hl2ss microphone streaming, and build steps |
| [`study/`](study/README.md) | Protocol, questionnaires, scoring procedures, anonymized responses of the 20 participants, analysis code, and numerical results |
| [`LICENSE`](LICENSE) | GNU GPL v3.0 for the original code and materials in this repository |
| [`LICENSES/hl2ss.txt`](LICENSES/hl2ss.txt) | License of the bundled hl2ss plugin |
| [`CITATION.cff`](CITATION.cff) | Citation metadata |

## Reproduce the study analyses

Python 3.9 to 3.12 is required. From the `study/` folder:

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python analysis/run_all.py
```

The scripts recompute every score and statistic from the anonymized responses and check them against the expected results. See [`study/README.md`](study/README.md) for details.

## Build the application

See [`hololens-app/README.md`](hololens-app/README.md). 

## Related work

The application builds on [SafeARCross](https://github.com/nap-it/SafeARCross) ([paper](https://doi.org/10.1145/3640792.3675734)). The interaction choices were informed by an online survey reported in *Evaluating Strategies for Multimodal Bidirectional Interactions between Pedestrians and AVs* ([arXiv:2611.33581](https://arxiv.org/abs/2611.33581)); its materials are in [nap-it/multimodal-vru-av-interactions](https://github.com/nap-it/multimodal-vru-av-interactions).

## Citation

The paper is under review; its reference will be added here once published. Until then, cite this repository using [`CITATION.cff`](CITATION.cff).

## License

The original code and study materials in this repository are licensed under the [GNU General Public License v3.0](LICENSE). The bundled hl2ss plugin and its Unity scripts are distributed under their own license ([`LICENSES/hl2ss.txt`](LICENSES/hl2ss.txt)): BSD-3-Clause with the Commons Clause, which does not permit selling software whose value derives substantially from it.
