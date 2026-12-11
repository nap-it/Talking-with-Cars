using System;
using System.Collections;
using System.Collections.Generic;
using UnityEngine;
using M2MqttUnity.Examples;

/// <summary>
/// This script handles the voice interaction system for the application.
/// The input is the Raspberry Pi sending the DENM to the vehicle through ITS-G5.
/// It listens for CAM and DENM messages from the vehicle to show the vehicle's intention to the voice interaction.
/// </summary>
public class AVFeedback : MonoBehaviour
{
    private bool enabled = true;
    private MQTTLocal mqttClient;
    public AudioSource warningAudioSource;
    public AudioSource approachingAudioSource;
    public GameObject warningSystem;
    private GameObject warningSystemInstance;
    public GameObject approachingSystem;
    private GameObject approachingSystemInstance;
    public GameObject yieldSystem;
    private GameObject yieldSystemInstance;
    private Coroutine destroyCoroutine;
    public bool camReceived = false;
    public bool denmReceived= false;

    // Start is called before the first frame update
    void Start()
    {
        mqttClient = GameObject.FindObjectOfType<MQTTLocal>();
        warningAudioSource.spatialBlend = 0.0f;  // 2D sound
        approachingAudioSource.spatialBlend = 0.0f;  // 2D sound
    }

    // Update is called once per frame
    void Update()
    {
        // Don't send the messages if it's not enabled
        if (!enabled) return;
    }

    public void ToggleAVFeedback()
    {
        enabled = !enabled;
        if (enabled)
        {
            // Enable the AVFeedback system
            Debug.Log("AVFeedback system enabled.");
        }
        else
        {
            // Disable the AVFeedback system
            Debug.Log("AVFeedback system disabled.");
            if (warningSystemInstance != null)
            {
                Destroy(warningSystemInstance);
            }
            if (yieldSystemInstance != null)
            {
                Destroy(yieldSystemInstance);
            }
            if (approachingSystemInstance != null)
            {
                Destroy(approachingSystemInstance);
            }
            camReceived = false;
            denmReceived = false;
        }
    }

    public void IssueWarning()
    {
        // Be sure that the approaching system is not issued, so they dont overlap
        if (approachingSystemInstance != null)
        {
            Destroy(approachingSystemInstance);
        }
        // Only issue warning if not already issued
        if (warningSystemInstance == null)
        {
            // Instantiate the warningSystem GameObject as a child of Canvas
            warningSystemInstance = Instantiate(warningSystem, GameObject.Find("MRTK XR Rig/Camera Offset/Main Camera/Canvas").transform);
            // Adjust the rect transform of the warningSystemInstance
            RectTransform rectTransform = warningSystemInstance.GetComponent<RectTransform>();
            rectTransform.anchoredPosition = new Vector3(0, -90, 0f);
            warningSystemInstance.SetActive(true);
            warningAudioSource.Play();
        }
    }

    public void IssueYielding()
    {
        Debug.Log("Issuing yielding from AVFeedback");
        // Be sure that the warning system is not issued, so they dont overlap
        if (warningSystemInstance != null)
        {
            Destroy(warningSystemInstance);
        }
        if (approachingSystemInstance != null)
        {
            Destroy(approachingSystemInstance);
        }
        // Only issue approaching if not already issued
        if (yieldSystemInstance == null)
        {
            // Instantiate the warningSystem GameObject as a child of Canvas
            yieldSystemInstance = Instantiate(yieldSystem, GameObject.Find("MRTK XR Rig/Camera Offset/Main Camera/Canvas").transform);
            // Adjust the rect transform of the yieldSystemInstance
            RectTransform rectTransform = yieldSystemInstance.GetComponent<RectTransform>();
            rectTransform.anchoredPosition = new Vector3(0, -90, 0f);
            yieldSystemInstance.SetActive(true);
        }
    }

    public void IssueApproaching()
    {
        // Be sure that the warning system is not issued, so they dont overlap
        if (warningSystemInstance != null)
        {
            Destroy(warningSystemInstance);
        }
        // Only issue approaching if not already issued
        if (approachingSystemInstance == null)
        {
            // Instantiate the warningSystem GameObject as a child of Canvas
            approachingSystemInstance = Instantiate(approachingSystem, GameObject.Find("MRTK XR Rig/Camera Offset/Main Camera/Canvas").transform);
            // Adjust the rect transform of the warningSystemInstance
            RectTransform rectTransform = approachingSystemInstance.GetComponent<RectTransform>();
            rectTransform.anchoredPosition = new Vector3(0, -90, 0f);
            approachingSystemInstance.SetActive(true);
            approachingAudioSource.Play();
        }
    }

    // Vehicle sends CAM which triggers the warning system for the VRU to stop
    public void SetCAMCoordinates(double latitude, double longitude)
    {
        if (!enabled) return;

        if (!camReceived) {
            camReceived = true;
            // Instantiate the warningSystem GameObject as a child of Canvas
            warningSystemInstance = Instantiate(warningSystem, GameObject.Find("MRTK XR Rig/Camera Offset/Main Camera/Canvas").transform);
            // Adjust the rect transform of the warningSystemInstance
            RectTransform rectTransform = warningSystemInstance.GetComponent<RectTransform>();
            rectTransform.anchoredPosition = new Vector3(0, -90, 0f);
            warningSystemInstance.SetActive(true);
            warningAudioSource.Play();
        }
    }

    // Vehicle stops and a DENM is sent a signal to the VRU that it's safe to proceed
    public void SetDENMCoordinates(double latitude, double longitude)
    {
        if (!enabled) return;

        if (!denmReceived){
            denmReceived = true;
            if (camReceived){
                Destroy(warningSystemInstance);

                yieldSystemInstance = Instantiate(yieldSystem, GameObject.Find("MRTK XR Rig/Camera Offset/Main Camera/Canvas").transform);
                // Adjust the rect transform of the yieldSystemInstance
                RectTransform rectTransform = yieldSystemInstance.GetComponent<RectTransform>();
                rectTransform.anchoredPosition = new Vector3(0, -90, 0f);
                yieldSystemInstance.SetActive(true);
            }
        }
    }
}