# Talking with Cars — HoloLens 2 application

Unity project of the HoloLens 2 application used in the *Talking with Cars* user study. The app warns a pedestrian that a vehicle is approaching, streams their speech to a recognition service, and shows when the vehicle yields.

## How the app works

The app connects to an MQTT broker and shows head-locked notifications at the top center of the field of view:

- **Approach warning:** a red *VEHICLE APPROACHING* notification with a tone.
- **Yielding acknowledgment:** a blue *YIELDING TO CROSS* notification with a pedestrian-crossing icon.

The bundled hl2ss plugin streams the headset microphone to the speech service.

In the study, participants wore the headset in three conditions. In *No AR* no notifications were shown. In *AR* and *Voice* the approach warning and tone were presented at 18 m. In *Voice*, participants could also say a stop request (for example "Car, stop"), and the yielding notification acknowledged that the vehicle was yielding. The triggers are published to the broker by services outside the app.

### MQTT interface

[`MQTTLocal.cs`](Assets/Scripts/MQTTLocal.cs) subscribes to the topics below and forwards them through [`Middleware.cs`](Assets/Scripts/Middleware.cs) to [`AVFeedback.cs`](Assets/Scripts/AVFeedback.cs). Every payload must be a JSON object. Send `{}` when the topic carries no data; payloads that are not JSON are logged and ignored.

| Topic | Payload | Effect |
| --- | --- | --- |
| `issue_approaching` | `{}` | Shows the approach warning and plays its tone. |
| `issue_yielding` | `{}` | Shows the yielding acknowledgment and removes any other notification. |
| `toggle_avfeedback` | `{}` | Turns the vehicle notifications off or back on. Turning them off removes visible notifications and re-arms the CAM/DENM triggers below. |
| `issue_warning` | `{}` | Shows the SafeARCross collision warning and plays its tone. |
| `vanetza/out/cam` | Vanetza-NAP CAM | Shows the collision warning once when `stationID` is `157`, the study vehicle. Change the ID in `MQTTLocal.cs` for another vehicle. |
| `cws` | `{}` | Same as a CAM from the study vehicle. |
| `vanetza/out/denm` | Vanetza-NAP DENM | After a CAM trigger, replaces the collision warning with the yielding acknowledgment (once). |
| `yield` | `{}` | Same as a DENM. |

The remaining subscriptions (VAM, MAPEM, SPATEM, `light`, `cam_decoded`, `vam_set_heading`) feed SafeARCross features that are still in the project but were not used in this study.

### Microphone stream (hl2ss)

The app streams the headset's sensors, including the microphone, with the Unity plugin of [HoloLens 2 Sensor Streaming](https://github.com/jdibenes/hl2ss) (hl2ss). [`Hololens2SensorStreaming.cs`](Assets/Scripts/Hololens2SensorStreaming.cs) starts the plugin with all streams enabled when the scene loads. [`BuildPostProcessor.cs`](Assets/Editor/BuildPostProcessor.cs) adds the restricted capabilities hl2ss needs (`perceptionSensorsExperimental` and `backgroundSpatialPerception`) to the generated `Package.appxmanifest`, so the manifest does not need manual edits.

#### Custom plugin build

The bundled [`hl2ss.dll`](Assets/Plugins/WSA/hl2ss.dll) is not an official hl2ss release. We built it from upstream hl2ss at commit [`5afcdbd`](https://github.com/jdibenes/hl2ss/tree/5afcdbd072630d86f7d00b36e0a7492781ca74f6) (June 2025, after release v1.0.37.0) so that the streams use the ports of our deployment. It differs from upstream in two ways:

- **Ports.** Every stream port is moved from 3800–3821 to **30800–30821** (the upstream port plus 27000), set in `hl2ss/hl2ss/server_ports.h`. The microphone is on **30811** instead of 3811.
- **Headset as client.** The build includes an option for the headset to connect out to a host instead of waiting for clients. Upstream added this experimentally in June 2025 and removed it before release v1.0.38.0, so no official release has it.

<details>
<summary>Port numbers in this build</summary>

| Interface | Upstream | This build |
| --- | --- | --- |
| Research Mode left-front camera | 3800 | 30800 |
| Research Mode left-left camera | 3801 | 30801 |
| Research Mode right-front camera | 3802 | 30802 |
| Research Mode right-right camera | 3803 | 30803 |
| Research Mode depth AHAT | 3804 | 30804 |
| Research Mode depth Long Throw | 3805 | 30805 |
| Research Mode accelerometer | 3806 | 30806 |
| Research Mode gyroscope | 3807 | 30807 |
| Research Mode magnetometer | 3808 | 30808 |
| Remote configuration | 3809 | 30809 |
| Front camera (PV) | 3810 | 30810 |
| **Microphone** | **3811** | **30811** |
| Spatial input | 3812 | 30812 |
| Spatial mapping | 3813 | 30813 |
| Scene understanding | 3814 | 30814 |
| Voice input | 3815 | 30815 |
| Unity message queue | 3816 | 30816 |
| Extended eye tracking | 3817 | 30817 |
| Extended audio | 3818 | 30818 |
| Extended video | 3819 | 30819 |
| Guest message queue | 3820 | 30820 |
| Extended depth | 3821 | 30821 |

</details>

Clients must use the shifted ports. With the hl2ss Python client, use the version from the same upstream commit and add 27000 to the constants in the `StreamPort` and `IPCPort` classes of `viewer/hl2ss.py` (for example, `MICROPHONE = 30811`).

#### Using an official hl2ss release instead

To use the default ports with an unmodified hl2ss:

1. Download `plugin_unity_<version>.zip` from the [hl2ss releases](https://github.com/jdibenes/hl2ss/releases). The scripts in this project match releases v1.0.37.0 and v1.0.38.0.
2. Replace `Assets/Plugins/WSA/hl2ss.dll` with `Assets/Plugins/WSA/hl2ss.dll` from the zip. Keep the existing `hl2ss.dll.meta`, which limits the plugin to UWP builds.
3. Keep this project's C# scripts. `hl2ss.cs` and the other hl2ss scripts are the same as in those releases, except `RemoteUnityScene.cs`, where an MRTK2 text-to-speech call is commented out because the project uses MRTK3.
4. Connect clients on the default ports (microphone: 3811) with the hl2ss Python client from the same release.

The official releases do not include the headset-as-client option.

## Requirements

- Windows 10 or 11.
- Unity **2022.3.10f1** with the *Universal Windows Platform Build Support* module.
- Visual Studio 2022 with the *Universal Windows Platform development* workload (including the C++ (v143) Universal Windows Platform tools and a Windows SDK) and *Desktop development with C++*. See Microsoft's [tool installation guide](https://learn.microsoft.com/en-us/windows/mixed-reality/develop/install-the-tools).
- Git. Unity fetches the UnityFigmaBridge package from GitHub.
- A Microsoft HoloLens 2 with Developer Mode enabled.
- An MQTT broker reachable from the headset, such as [Mosquitto](https://mosquitto.org/).

## Build and deploy

1. Clone the repository:

   ```sh
   git clone https://github.com/nap-it/talking-with-cars.git
   ```

2. In Unity Hub, choose **Add project from disk**, select the `hololens-app` folder, and open it with Unity 2022.3.10f1. The MRTK packages are bundled in `Packages/MixedReality/`, so the first import takes a while.
3. Open `Assets/Scenes/MainScene.unity`.
4. In **File > Build Settings**, select **Universal Windows Platform** and choose **Switch Platform**. Set **Architecture** to **ARM64** and **Build configuration** to **Release**.
5. Select the `Scripts` GameObject in the scene. In the **MQTT Local** component, set **Broker Address** and **Broker Port** for your broker (the placeholder is `192.168.1.100:1883`), plus a user name and password if it requires them. The app connects at startup. The in-app settings menu also has a *Local Broker IP address* field that takes `host:port` from the HoloLens keyboard.
6. Create a signing certificate in **Edit > Project Settings > Player**, under the Universal Windows Platform tab, in **Publishing Settings > Certificate > Create**. The `.pfx` file is ignored by git.
7. In **File > Build Settings**, choose **Build** and select an output folder such as `Builds/`, which git ignores.
8. Open the generated `.sln` in Visual Studio 2022. Select **Release**, **ARM64**, and **Device** (USB) or **Remote Machine** (the headset's IP address), then choose **Debug > Start Without Debugging**. Microsoft's [build and deploy guide](https://learn.microsoft.com/en-us/windows/mixed-reality/develop/unity/build-and-deploy-to-hololens) covers this step in detail.
9. On first launch, allow access to the microphone, camera, and spatial perception.

OpenXR with the Microsoft HoloLens feature group and the UWP capabilities (Microphone, WebCam, SpatialPerception, InternetClient, InternetClientServer, PrivateNetworkClientServer) are already configured in the project.

## Try it without a vehicle

With the app running and connected to the broker, publish the triggers by hand:

```sh
mosquitto_pub -h <broker> -t issue_approaching -m '{}'   # approach warning
mosquitto_pub -h <broker> -t issue_yielding -m '{}'      # yielding acknowledgment
mosquitto_pub -h <broker> -t toggle_avfeedback -m '{}'   # notifications off (clears the view)
mosquitto_pub -h <broker> -t toggle_avfeedback -m '{}'   # notifications back on
```

To receive the microphone audio, connect an hl2ss client to the headset's IP address on port 30811 (3811 with an official hl2ss release).
