using System.Collections.Generic;
using System.Threading.Tasks;
using UnityEngine;
using UnityEngine.XR;
using UnityEngine.Events;
using MixedReality.Toolkit.Subsystems;
using MixedReality.Toolkit;

public class GestureDetector : MonoBehaviour
{
    [Header("Hand Tracking Settings")]
    [SerializeField] private Handedness hand = Handedness.Right;
    private HandsAggregatorSubsystem handAggregator;

    [Header("Gesture Detection Settings")]
    public List<GestureTemplate> gestureTemplates = new List<GestureTemplate>();
    private List<HandFrame> currentFrames = new List<HandFrame>();  // Sliding window of recorded frames
    private int maxBufferSize = 0;   

    [Header("Events")]
    public UnityEvent OnRecognised;
    public UnityEvent OnDerecognised;

    private bool enabled = false;

    // Define the joints to record (should match those in the recorder)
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

    };

    // (Optional) For feedback on a target object.
    public GameObject targetObject;
    public Material material;

    private void Awake()
    {
        handAggregator = XRSubsystemHelpers.GetFirstRunningSubsystem<HandsAggregatorSubsystem>();
        if (handAggregator == null)
        {
            Debug.LogError("No running HandsAggregatorSubsystem found. Check MRTK3 hand tracking configuration.");
        }

        if (gestureTemplates == null)
        {
            Debug.LogError("GestureTemplates not assigned. Please assign a template in the Inspector.");
            return;
        }
        
        // Get Max Buffer Size from GestureTemplates
        for (int i = 0; i < gestureTemplates.Count; i++)
        {
            if (gestureTemplates[i].frames.Count > maxBufferSize)
                maxBufferSize = gestureTemplates[i].frames.Count;
        }
        Debug.Log("Buffer Size: " + maxBufferSize);
    }

    public void ToggleGestureDetection()
    {
        enabled = !enabled;
        if (enabled)
            Debug.Log("Gesture detector enabled.");
        else
            Debug.Log("Gesture detector disabled.");
    }

    private void FixedUpdate()
    {
        if (!enabled) return;

        // Capture the current hand frame (a set of joint positions)
        HandFrame frame = GetHandFrame();
        currentFrames.Add(frame);
        if (currentFrames.Count > maxBufferSize)
        {
            currentFrames.RemoveAt(0);
        }

        // Optionally, check that there is sufficient movement based on the palm (joint 0).
        float totalMovement = ComputePalmMovement(currentFrames);
        if (totalMovement < 0.01f)
            return;

        float bestMargin = float.MinValue;
        GestureTemplate bestTemplate = null;
        object lockObj = new object();

        // Process each template in parallel.
        Parallel.ForEach(gestureTemplates, template =>
        {
            int templateSize = template.frames.Count;
            // We can only compare if we have at least as many frames as the template requires.
            if (currentFrames.Count >= templateSize)
            {
                // Extract the sub-window: the last 'templateSize' frames.
                List<HandFrame> liveSubWindow = currentFrames.GetRange(currentFrames.Count - templateSize, templateSize);
                // Normalize the sub-window (translation and yaw normalization)
                List<HandFrame> normalizedLive = NormalizeGesture(liveSubWindow);
                // Compute the DTW distance between the normalized live sub-window and the template frames.
                float distance = DTWUtility.ComputeDTWDistance(normalizedLive, template.frames);
                
                // ! Debugging: Log the distance for a template.
                // Debug.Log(template.gestureName);
                // if (template.gestureName == "ProceedLeft")
                //     Debug.Log("Distance: " + distance + " for template: " + template.gestureName);
                
                // Check if this candidate passes the template’s threshold.
                if (distance < template.dtwThreshold)
                {
                    // Compute how much below threshold it is
                    float margin = template.dtwThreshold - distance;
                    
                    lock (lockObj)
                    {
                        if (margin > bestMargin)
                        {
                            bestMargin = margin;
                            bestTemplate = template;
                        }
                    }
                }
            }
        });

        if (bestMargin > float.MinValue)
        {
            Debug.Log("Best margin: " + bestMargin);
        }
        
        if (bestTemplate != null)
        {
            Debug.Log("Gesture recognized: " + bestTemplate.gestureName + " with margin " + bestMargin);
            
            //! Debugging with GameObjects
            if (targetObject != null)
            {
                targetObject.SetActive(!targetObject.activeSelf);
                targetObject.GetComponent<Renderer>().material = material;
                
                if (bestTemplate.gestureName == "Caution")
                    targetObject.GetComponent<Renderer>().material.color = Color.yellow;
                else if (bestTemplate.gestureName == "Swipe")
                    targetObject.GetComponent<Renderer>().material.color = Color.green;
            }
            
            // Clear the buffer so that we only trigger one event.
            OnRecognised?.Invoke();
            currentFrames.Clear();
            Invoke("ResetTargetObject", 2f);
            OnDerecognised?.Invoke();
        }
    }

    /// <summary>
    /// Collects the current hand frame by recording the positions of the specified joints.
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
    /// 2. Rotating the gesture so that the palm displacement from the first to second frame aligns with +X.
    /// </summary>
    private List<HandFrame> NormalizeGesture(List<HandFrame> frames)
    {
        List<HandFrame> normalized = new List<HandFrame>();
        if (frames == null || frames.Count == 0)
            return normalized;
        // Use the palm (joint index 0) of the first frame as the origin.
        Vector3 origin = frames[0].jointPositions[0];
        foreach (HandFrame frame in frames)
        {
            HandFrame normFrame = new HandFrame();
            foreach (Vector3 pos in frame.jointPositions)
            {
                normFrame.jointPositions.Add(pos - origin);
            }
            normalized.Add(normFrame);
        }

        if (normalized.Count < 2)
            return normalized;

        // Compute the palm displacement in the first two frames.
        Vector3 disp = normalized[1].jointPositions[0];
        if (disp.magnitude < 0.0001f)
            return normalized;

        // Calculate the yaw angle (in the XZ plane) of the displacement.
        float angle = Mathf.Atan2(disp.z, disp.x);
        // Rotate all frames about the Y-axis by -angle.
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

    /// <summary>
    /// Computes the total movement of the palm (joint 0) across the frames.
    /// </summary>
    private float ComputePalmMovement(List<HandFrame> frames)
    {
        float total = 0f;
        for (int i = 1; i < frames.Count; i++)
        {
            total += Vector3.Distance(frames[i - 1].jointPositions[0], frames[i].jointPositions[0]);
        }
        return total;
    }

    private void ResetTargetObject()
    {
        if (targetObject != null)
        {
            targetObject.SetActive(false);
        }
    }
}
