using UnityEngine;

public class ForceCameraOffset : MonoBehaviour
{
    public Vector3 offset = new Vector3(0, 0, -0.5f); // Move the camera backward

    void Start()
    {
        Invoke(nameof(ApplyCameraOffset), 0.1f); // Delay to ensure tracking initializes
    }

    void ApplyCameraOffset()
    {
        Transform cameraTransform = Camera.main?.transform;
        if (cameraTransform != null)
        {
            cameraTransform.position += offset;
            Debug.Log("Camera position adjusted: " + cameraTransform.position);
        }
        else
        {
            Debug.LogWarning("Main Camera not found!");
        }
    }
}
