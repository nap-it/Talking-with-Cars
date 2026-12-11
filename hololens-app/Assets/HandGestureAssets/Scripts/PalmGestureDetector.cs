// using System;
// using System.Collections.Generic;
// using UnityEngine;
// using UnityEngine.Events;
// using UnityEngine.XR;
// using MixedReality.Toolkit.Input;
// using MixedReality.Toolkit.Subsystems;
// using MixedReality.Toolkit;

// namespace CustomStaticGestureDetector
// {
//     /// <summary>
//     /// MRTK3-based Gesture Detector for palm-based gestures.
//     /// </summary>
//     public class PalmGestureDetector : MonoBehaviour
//     {
//         [SerializeField]
//         private List<Gesture> gestures = new List<Gesture>();  // Saved gestures

//         [SerializeField]
//         private float gestureRecogThresh = 0.25f; // Allowed margin of error

//         // Default to Right if your MRTK3 doesn't define Handedness.Any
//         [SerializeField]
//         private Handedness handedness = Handedness.Right;

//         private Gesture prevGesture;

//         /// <summary>
//         /// MRTK3's HandsAggregatorSubsystem for retrieving hand joint poses.
//         /// </summary>
//         private HandsAggregatorSubsystem handAggregator;

//         private void Awake()
//         {
//             // Acquire MRTK3's HandsAggregatorSubsystem
//             // If your MRTK3 configuration already creates a running aggregator, this should find it.
//             handAggregator = XRSubsystemHelpers.GetFirstRunningSubsystem<HandsAggregatorSubsystem>();
//             if (handAggregator == null)
//             {
//                 Debug.LogError(
//                     "PalmGestureDetector: No running HandsAggregatorSubsystem found. " +
//                     "Ensure MRTK3 hand tracking is set up and running.");
//             }
//         }

//         private void Start()
//         {
//             // Additional setup if needed.
//         }

//         private void FixedUpdate()
//         {
//             if (handAggregator == null) { return; }

//             // Attempt to find which (if any) gesture is recognized
//             Gesture currentDetectedGesture = TryRecogniseGesture();

//             bool hasRecognisedGesture = !currentDetectedGesture.Equals(default(Gesture));
//             bool prevWasValid = !prevGesture.Equals(default(Gesture));

//             // If newly recognized or changed from previous
//             if (hasRecognisedGesture && !currentDetectedGesture.Equals(prevGesture))
//             {
//                 // If we had a valid previous gesture, invoke its "onDerecognise"
//                 if (prevWasValid)
//                 {
//                     prevGesture.onDerecognise?.Invoke();
//                 }

//                 prevGesture = currentDetectedGesture;
//                 currentDetectedGesture.onRecognise?.Invoke();
//                 Debug.Log($"TRIGGERED {currentDetectedGesture.name}");
//             }
//             // If we lost recognition of a gesture we previously had
//             else if (!hasRecognisedGesture && !currentDetectedGesture.Equals(prevGesture))
//             {
//                 prevGesture.onDerecognise?.Invoke();
//                 prevGesture = currentDetectedGesture;
//             }
//         }

//         /// <summary>
//         /// [ContextMenu] method to save the current joint configuration to the Gestures list.
//         /// </summary>
//         [ContextMenu("Save Gesture")]
//         private void SaveGesture()
//         {
//             if (handAggregator == null)
//             {
//                 Debug.LogWarning("SaveGesture: HandsAggregatorSubsystem is not running.");
//                 return;
//             }

//             // Create a new gesture container
//             Gesture newGesture = InitialiseNewGesture();
//             newGesture.handedness = handedness;

//             // Optional: If you want to do something with the palm pose
//             // (currently not used in the rest of the function)
//             if (TryGetJointPose(TrackedHandJoint.Palm, handedness, out Pose palmPose))
//             {
//                 // e.g., store or log the palm position/rotation
//             }

//             // For each possible joint, try to get the joint pose and store relative data
//             foreach (TrackedHandJoint joint in Enum.GetValues(typeof(TrackedHandJoint)))
//             {
//                 if (TryGetJointPose(joint, handedness, out Pose pose))
//                 {
//                     // Create a HandJointPose from the Unity Pose
//                     HandJointPose handJointPose = new HandJointPose(pose.position, pose.rotation, 1.0f);

//                     // Add to gesture
//                     newGesture.joints.Add(joint);
//                     newGesture.jointPoses.Add(handJointPose);
//                     newGesture.gestureJointData.Add(joint, handJointPose);

//                     // Local position relative to this transform
//                     Vector3 localPos = transform.InverseTransformPoint(pose.position);

//                     newGesture.positionsFromPalm.Add(localPos);
//                     newGesture.gestureJointPositionData.Add(joint, localPos);
//                 }
//             }

//             gestures.Add(newGesture);
//             Debug.Log($"Saved gesture '{newGesture.name}' for hand: {handedness}.");
//         }

//         /// <summary>
//         /// Creates a blank gesture struct with all necessary lists/dictionaries initialized.
//         /// </summary>
//         private Gesture InitialiseNewGesture()
//         {
//             return new Gesture
//             {
//                 name = "New Gesture",

//                 gestureJointData = new Dictionary<TrackedHandJoint, HandJointPose>(),
//                 gestureJointPositionData = new Dictionary<TrackedHandJoint, Vector3>(),

//                 joints = new List<TrackedHandJoint>(),
//                 jointPoses = new List<HandJointPose>(),
//                 positionsFromPalm = new List<Vector3>(),

//                 onRecognise = new UnityEvent(),
//                 onDerecognise = new UnityEvent()
//             };
//         }

//         /// <summary>
//         /// Prints out palm positions for debug (Right & Left).
//         /// Demonstrates how to retrieve palm joint poses in MRTK3.
//         /// </summary>
//         [ContextMenu("Print Palm Gesture")]
//         private void PrintPalmGestureData()
//         {
//             if (handAggregator == null)
//             {
//                 Debug.LogError("No HandsAggregatorSubsystem found for PrintPalmGestureData().");
//                 return;
//             }

//             string toPrint = "";

//             // Attempt to get palm pose for Right hand
//             if (TryGetJointPose(TrackedHandJoint.Palm, Handedness.Right, out Pose rightPalm))
//             {
//                 toPrint += $"RightPalm: {rightPalm.position}\n";
//             }
//             else
//             {
//                 toPrint += "RightPalm: (unavailable)\n";
//             }

//             // Attempt to get palm pose for Left hand
//             if (TryGetJointPose(TrackedHandJoint.Palm, Handedness.Left, out Pose leftPalm))
//             {
//                 toPrint += $"LeftPalm: {leftPalm.position}\n";
//             }
//             else
//             {
//                 toPrint += "LeftPalm: (unavailable)\n";
//             }

//             Debug.Log(toPrint);
//         }

//         /// <summary>
//         /// Looks through all known gestures, returns the one that best matches the current joint poses.
//         /// </summary>
//         private Gesture TryRecogniseGesture()
//         {
//             Gesture bestGesture = default;
//             float bestDistance = float.MaxValue;

//             foreach (Gesture gesture in gestures)
//             {
//                 float distance = CompareGestureDistancesToCurrent(gesture);
//                 if (distance < gestureRecogThresh && distance < bestDistance)
//                 {
//                     bestGesture = gesture;
//                     bestDistance = distance;
//                 }
//             }
//             return bestGesture;
//         }

//         /// <summary>
//         /// Compares the current hand's joint positions to the stored gesture, 
//         /// returning a sum of distances in local space.
//         /// </summary>
//         private float CompareGestureDistancesToCurrent(Gesture gesture)
//         {
//             if (handAggregator == null) 
//                 return Mathf.Infinity;

//             float distanceSum = 0f;

//             // We iterate over each joint stored in that gesture
//             for (int i = 0; i < gesture.joints.Count; i++)
//             {
//                 TrackedHandJoint joint = gesture.joints[i];
//                 Vector3 savedLocalPos = gesture.positionsFromPalm[i];

//                 // Grab the current joint pose
//                 if (TryGetJointPose(joint, gesture.handedness, out Pose currentPose))
//                 {
//                     // Convert current joint's position to local space of this transform
//                     Vector3 currentLocal = transform.InverseTransformPoint(currentPose.position);

//                     distanceSum += Vector3.Distance(savedLocalPos, currentLocal);

//                     if (distanceSum > gestureRecogThresh)
//                     {
//                         // Exceeds threshold => no need to check more
//                         return Mathf.Infinity;
//                     }
//                 }
//             }

//             // If no distance was accumulated or is zero, treat as not recognized
//             if (Mathf.Approximately(distanceSum, 0f))
//             {
//                 return Mathf.Infinity;
//             }

//             return distanceSum;
//         }

//         /// <summary>
//         /// MRTK3 wrapper for retrieving a joint pose from the aggregator.
//         /// Returns true if successful, with the result in poseOut.
//         /// </summary>
//         private bool TryGetJointPose(TrackedHandJoint joint, Handedness hand, out Pose poseOut)
//         {
//             poseOut = default;
//             if (handAggregator == null) 
//                 return false;

//             // Convert MRTK's Handedness to Unity XRNode
//             XRNode node = (hand == Handedness.Left) ? XRNode.LeftHand : XRNode.RightHand;

//             // Many MRTK3 versions define: bool TryGetJoint(TrackedHandJoint joint, XRNode node, out HandJointPose pose)
//             if (handAggregator.TryGetJoint(joint, node, out HandJointPose aggregatorPose))
//             {
//                 poseOut = new Pose(aggregatorPose.Position, aggregatorPose.Rotation);
//                 return true;
//             }

//             return false;
//         }
//     }
// }
