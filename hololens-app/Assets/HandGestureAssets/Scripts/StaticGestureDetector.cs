using System;
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.Events;
using UnityEngine.XR;
using UnityEngine.SubsystemsImplementation;
using MixedReality.Toolkit.Input;
using MixedReality.Toolkit.Subsystems;
using MixedReality.Toolkit;

namespace CustomStaticGestureDetector
{
    /// <summary>
    /// Demonstration of a MRTK3-based Gesture Detector that uses the HandsAggregatorSubsystem.
    /// </summary>
    public class StaticGestureDetector : MonoBehaviour
    {
        [SerializeField]
        private float gestureRecogThresh = 0.25f; // Allowed margin of error

        // Some MRTK3 versions do NOT define Handedness.Any, so default to Right.
        [SerializeField]
        private Handedness defaultHandedness = Handedness.Right;

        [SerializeField]
        private bool DEBUGMODE = false;

        /// <summary>
        /// MRTK3 hands aggregator subsystem for retrieving joint data.
        /// </summary>
        private HandsAggregatorSubsystem handAggregator;

        [SerializeField]
        private List<Gesture> gestures = new List<Gesture>();

        private Gesture prevGesture;

        private void Awake()
        {
            // Attempt to get a running HandsAggregatorSubsystem that MRTK3 has already created.
            // If your MRTK3 profile is set up correctly, one should already exist.
            handAggregator = XRSubsystemHelpers.GetFirstRunningSubsystem<HandsAggregatorSubsystem>();
            if (handAggregator == null)
            {
                Debug.LogError("StaticGestureDetector: No running HandsAggregatorSubsystem found." +
                               "Make sure MRTK3's hand tracking is configured and running in your scene.");
            }
        }

        private void Update()
        {
            if (DEBUGMODE)
            {
                CheckKeyPresses();
            }
        }

        private void FixedUpdate()
        {
            if (handAggregator == null) { return; }

            // Attempt to find the best matching gesture
            Gesture currentDetectedGesture = TryRecogniseGesture();

            bool hasRecognisedGesture = !currentDetectedGesture.Equals(default(Gesture));
            bool hadPrevGesture = !prevGesture.Equals(default(Gesture));

            // If newly recognized or changed from previous
            if (hasRecognisedGesture && !currentDetectedGesture.Equals(prevGesture))
            {
                // If there was a valid previous gesture, fire its onDerecognise event
                if (hadPrevGesture)
                {
                    prevGesture.onDerecognise?.Invoke();
                }

                // Update the gesture and fire onRecognise
                prevGesture = currentDetectedGesture;
                currentDetectedGesture.onRecognise?.Invoke();
            }
            // If we lost a previously recognized gesture
            else if (!hasRecognisedGesture && !currentDetectedGesture.Equals(prevGesture))
            {
                prevGesture.onDerecognise?.Invoke();
                prevGesture = currentDetectedGesture;
            }
        }

        /// <summary>
        /// Checks key presses in debug mode to save gestures.
        /// </summary>
        private void CheckKeyPresses()
        {
            if (Input.GetKeyDown(KeyCode.Space))
            {
                SaveGestureDefault();
            }
            if (Input.GetKeyDown(KeyCode.LeftArrow))
            {
                SaveGestureLeft();
            }
            if (Input.GetKeyDown(KeyCode.RightArrow))
            {
                SaveGestureRight();
            }
        }

        [ContextMenu("Save Left Gesture")]
        private void SaveGestureLeft()
        {
            SaveGesture(Handedness.Left);
        }

        [ContextMenu("Save Right Gesture")]
        private void SaveGestureRight()
        {
            SaveGesture(Handedness.Right);
        }

        [ContextMenu("Save Default Gesture")]
        private void SaveGestureDefault()
        {
            SaveGesture(defaultHandedness);
        }

        /// <summary>
        /// Creates a new Gesture record based on the current joint positions for the given hand.
        /// </summary>
        private void SaveGesture(Handedness handedness)
        {
            if (handAggregator == null)
            {
                Debug.LogWarning("SaveGesture: No HandsAggregatorSubsystem is running.");
                return;
            }

            XRNode node = (handedness == Handedness.Left) ? XRNode.LeftHand : XRNode.RightHand;

            // First, check if the aggregator can give us the entire hand's data.
            if (!handAggregator.TryGetEntireHand(node, out IReadOnlyList<HandJointPose> jointPoseList))
            {
                Debug.LogWarning($"Could not retrieve entire hand for {handedness}, skipping save.");
                return;
            }

            // If the aggregator returned a valid list, create a new gesture
            Gesture newGesture = new Gesture
            {
                name = "New Gesture",
                gestureJointData = new Dictionary<TrackedHandJoint, HandJointPose>(),
                gestureJointPositionData = new Dictionary<TrackedHandJoint, Vector3>(),
                joints = new List<TrackedHandJoint>(),
                jointPoses = new List<HandJointPose>(),
                positionsFromPalm = new List<Vector3>(),
                handedness = handedness
            };

            // We can get the palm from index 0 if the aggregator includes it there,
            // or you can find the index for the palm if it’s documented.
            // For safety, let's do a quick check:
            if (jointPoseList.Count <= (int)TrackedHandJoint.Palm)
            {
                Debug.LogWarning("Palm not included in jointPoseList, skipping save.");
                return;
            }

            HandJointPose palmPose = jointPoseList[(int)TrackedHandJoint.Palm];
            Vector3 palmPos = palmPose.Position;
            Quaternion palmRot = palmPose.Rotation;

            // Loop over the aggregator's returned list
            // Typically, the aggregator orders them by the TrackedHandJoint enum,
            // so index i = (TrackedHandJoint)i. 
            for (int i = 0; i < jointPoseList.Count; i++)
            {
                HandJointPose aggregatorPose = jointPoseList[i];
                TrackedHandJoint joint = (TrackedHandJoint)i;

                newGesture.joints.Add(joint);
                newGesture.jointPoses.Add(aggregatorPose);
                newGesture.gestureJointData.Add(joint, aggregatorPose);

                // local position from palm
                Vector3 localPos = InverseTransformPoint(palmPos, palmRot, Vector3.one, aggregatorPose.Position);
                newGesture.positionsFromPalm.Add(localPos);
                newGesture.gestureJointPositionData.Add(joint, localPos);
            }

            // Finally add it to our gestures list
            gestures.Add(newGesture);
            Debug.Log($"Saved gesture '{newGesture.name}' for {handedness} hand.");
        }

        /// <summary>
        /// Convert from world-space into local space relative to (refPos, refRot, refScale).
        /// Same function you've used before.
        /// </summary>
        private Vector3 InverseTransformPoint(
            Vector3 refPos, 
            Quaternion refRot, 
            Vector3 refScale, 
            Vector3 pos)
        {
            Matrix4x4 matrix = Matrix4x4.TRS(refPos, refRot, refScale);
            Matrix4x4 inverse = matrix.inverse;
            return inverse.MultiplyPoint3x4(pos);
        }

        /// <summary>
        /// Determines which of the saved gestures (if any) best matches the current hand pose.
        /// </summary>
        private Gesture TryRecogniseGesture()
        {
            Gesture bestGesture = default;
            float bestDistance = float.MaxValue;

            foreach (Gesture gesture in gestures)
            {
                float distance = CompareGestureDistancesToCurrent(gesture);
                if (distance <= gestureRecogThresh && distance < bestDistance)
                {
                    bestGesture = gesture;
                    bestDistance = distance;
                }
            }
            return bestGesture;
        }

        /// <summary>
        /// Sums the joint-by-joint distance in local palm space between current pose and a stored gesture.
        /// Returns Infinity if palm is missing or if threshold exceeded.
        /// </summary>
        private float CompareGestureDistancesToCurrent(Gesture gesture)
        {
            if (handAggregator == null)
                return Mathf.Infinity;

            // If we can't get the palm, we can't compute distances
            if (!TryGetJointPose(TrackedHandJoint.Palm, gesture.handedness, out Pose palmPose))
            {
                return Mathf.Infinity;
            }

            Vector3 palmPos = palmPose.position;
            Quaternion palmRot = palmPose.rotation;
            float distanceSum = 0f;

            // Compare each joint stored in the gesture
            for (int i = 0; i < gesture.joints.Count; i++)
            {
                TrackedHandJoint joint = gesture.joints[i];
                Vector3 savedPosFromPalm = gesture.positionsFromPalm[i];

                if (TryGetJointPose(joint, gesture.handedness, out Pose currentPose))
                {
                    // Convert current joint world pos to local offset from the palm
                    Vector3 currentLocalPos = InverseTransformPoint(palmPos, palmRot, Vector3.one, currentPose.position);
                    distanceSum += Vector3.Distance(savedPosFromPalm, currentLocalPos);

                    if (distanceSum > gestureRecogThresh)
                        return Mathf.Infinity; // Early out
                }
                else
                {
                    // If this joint is unavailable, treat it as a large mismatch
                    distanceSum += 9999f;
                }
            }

            if (Mathf.Approximately(distanceSum, 0f))
                return Mathf.Infinity;

            return distanceSum;
        }

        /// <summary>
        /// Attempts to fetch a joint pose from the aggregator, returning true if successful.
        /// </summary>
        private bool TryGetJointPose(TrackedHandJoint joint, Handedness hand, out Pose poseOut)
        {
            poseOut = default;
            if (handAggregator == null) 
                return false;

            // Convert MRTK's Handedness to Unity's XRNode
            XRNode node = (hand == Handedness.Left) ? XRNode.LeftHand : XRNode.RightHand;

            // MRTK3 aggregator typically defines this method signature:
            // bool TryGetJoint(TrackedHandJoint, XRNode, out HandJointPose)
            if (handAggregator.TryGetJoint(joint, node, out HandJointPose aggregatorPose))
            {
                poseOut = new Pose(aggregatorPose.Position, aggregatorPose.Rotation);
                return true;
            }

            return false;
        }
    }

    /// <summary>
    /// A struct to store information regarding custom gestures (MRTK3).
    /// </summary>
    [Serializable]
    public struct Gesture
    {
        public string name;

        public Dictionary<TrackedHandJoint, HandJointPose> gestureJointData;
        public Dictionary<TrackedHandJoint, Vector3> gestureJointPositionData;

        public List<TrackedHandJoint> joints;
        public List<HandJointPose> jointPoses;
        public List<Vector3> positionsFromPalm;

        public Handedness handedness;

        public UnityEvent onRecognise;
        public UnityEvent onDerecognise;
    }
}
