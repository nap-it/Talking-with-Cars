using System.Collections.Generic;
using UnityEngine;
using UnityEngine.XR;
using MixedReality.Toolkit.Subsystems;
using MixedReality.Toolkit;

public class GestureRecorder : MonoBehaviour
{
    // Reference to the gesture template asset (assign in Inspector)
    public GestureTemplate gestureTemplate;

    // For hand tracking (choose which hand to record)
    [SerializeField] private Handedness hand = Handedness.Right;
    private HandsAggregatorSubsystem handAggregator;

    // Recording flag and buffer for absolute hand frames.
    public bool isRecording = false;
    private List<HandFrame> recordedFrames = new List<HandFrame>();

    // Define which joints to record. Ensure Palm is first.
    private static readonly TrackedHandJoint[] jointsToRecord = new TrackedHandJoint[]
    {
        TrackedHandJoint.Palm,
        TrackedHandJoint.Wrist,
        TrackedHandJoint.ThumbMetacarpal,
        TrackedHandJoint.ThumbProximal,
        TrackedHandJoint.ThumbDistal,
        TrackedHandJoint.ThumbTip,
        TrackedHandJoint.IndexMetacarpal,
        TrackedHandJoint.IndexProximal,
        TrackedHandJoint.IndexIntermediate,
        TrackedHandJoint.IndexDistal,
        TrackedHandJoint.IndexTip,
        // Add additional joints if desired.
    };

    private void Awake()
    {
        handAggregator = XRSubsystemHelpers.GetFirstRunningSubsystem<HandsAggregatorSubsystem>();
        if (handAggregator == null)
        {
            Debug.LogError("No running HandsAggregatorSubsystem found. Check MRTK3 hand tracking configuration.");
        }
    }

    private void Update()
    {
        // For demo: press R to start recording, S to stop recording.
        if (Input.GetKeyDown(KeyCode.R))
        {
            StartRecording();
        }
        if (Input.GetKeyDown(KeyCode.S))
        {
            StopRecording();
        }

        if (isRecording)
        {
            // Record the current hand frame.
            HandFrame frame = GetHandFrame();
            recordedFrames.Add(frame);
        }
    }

    void StartRecording()
    {
        recordedFrames.Clear();
        isRecording = true;
        Debug.Log("Recording started...");
    }

    void StopRecording()
    {
        isRecording = false;
        if (gestureTemplate != null)
        {
            List<HandFrame> normalizedGesture = NormalizeGesture(recordedFrames);
            gestureTemplate.frames = normalizedGesture;
            Debug.Log($"Gesture recorded with {normalizedGesture.Count} normalized frames.");
            // Optional: Log a few frames for debugging.
            for (int i = 0; i < Mathf.Min(3, normalizedGesture.Count); i++)
            {
                Debug.Log($"Frame {i}: {normalizedGesture[i].jointPositions.Count} joint positions.");
            }
        }
        else
        {
            Debug.LogWarning("No gesture template assigned.");
        }
    }

    /// <summary>
    /// Records a HandFrame by collecting the positions for the desired joints.
    /// </summary>
    private HandFrame GetHandFrame()
    {
        HandFrame frame = new HandFrame();
        foreach (TrackedHandJoint joint in jointsToRecord)
        {
            Pose pose;
            if (TryGetJointPose(joint, hand, out pose))
            {
                frame.jointPositions.Add(pose.position);
            }
            else
            {
                // If not available, add a placeholder.
                frame.jointPositions.Add(Vector3.zero);
            }
        }
        return frame;
    }

    private bool TryGetJointPose(TrackedHandJoint joint, Handedness handedness, out Pose poseOut)
    {
        poseOut = default;
        if (handAggregator == null)
            return false;

        XRNode node = (handedness == Handedness.Left) ? XRNode.LeftHand : XRNode.RightHand;
        if (handAggregator.TryGetJoint(joint, node, out HandJointPose aggregatorPose))
        {
            poseOut = new Pose(aggregatorPose.Position, aggregatorPose.Rotation);
            return true;
        }
        return false;
    }

    /// <summary>
    /// Normalizes a gesture (list of HandFrames) by:
    /// 1. Translating all frames so that the palm of the first frame is at the origin.
    /// 2. Rotating the gesture so that the palm's displacement in the first two frames aligns with +X.
    /// </summary>
    private List<HandFrame> NormalizeGesture(List<HandFrame> frames)
    {
        List<HandFrame> normalized = new List<HandFrame>();
        if (frames == null || frames.Count == 0)
        {
            return normalized;
        }

        // Use the first frame's palm position (joint index 0) as origin.
        Vector3 origin = frames[0].jointPositions[0];

        // Translate all frames.
        foreach (HandFrame frame in frames)
        {
            HandFrame normFrame = new HandFrame();
            foreach (Vector3 pos in frame.jointPositions)
            {
                normFrame.jointPositions.Add(pos - origin);
            }
            normalized.Add(normFrame);
        }

        // Ensure there are at least two frames to compute a reference rotation.
        if (normalized.Count < 2)
        {
            return normalized;
        }

        // Compute the displacement of the palm between the first and second normalized frames.
        Vector3 firstPalm = normalized[0].jointPositions[0]; // should be zero after translation
        Vector3 secondPalm = normalized[1].jointPositions[0];
        Vector3 disp = secondPalm; // because firstPalm is zero
        if (disp.magnitude < 0.0001f)
        {
            return normalized;
        }

        // Calculate the yaw angle (in the XZ plane) of the displacement.
        float angle = Mathf.Atan2(disp.z, disp.x);

        // Rotate all frames around Y by -angle.
        for (int f = 0; f < normalized.Count; f++)
        {
            for (int j = 0; j < normalized[f].jointPositions.Count; j++)
            {
                Vector3 v = normalized[f].jointPositions[j];
                float cos = Mathf.Cos(-angle);
                float sin = Mathf.Sin(-angle);
                float newX = v.x * cos - v.z * sin;
                float newZ = v.x * sin + v.z * cos;
                normalized[f].jointPositions[j] = new Vector3(newX, v.y, newZ);
            }
        }
        return normalized;
    }
}
