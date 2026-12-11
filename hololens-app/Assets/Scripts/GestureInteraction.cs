using System.Collections;
using System.Collections.Generic;
using UnityEngine;
using M2MqttUnity.Examples;

public class GestureInteraction : MonoBehaviour
{
    private MQTTLocal mqttClient;
    private bool enabled = true;

    // Start is called before the first frame update
    void Start()
    {
        mqttClient = GameObject.FindObjectOfType<MQTTLocal>();
    }

    // Update is called once per frame
    void Update()
    {
        // Don't do anything
    }

    public void SendStopGesture()
    {
        if (!enabled) return;
        // Send the stop gesture message
        if (mqttClient.IsConnected()) mqttClient.Publish("gesture/stop", "triggerEvent");
        Debug.Log("Stop gesture sent");
    }

    public void SendProceedGesture()
    {
        if (!enabled) return;
        // Send the start gesture message
        if (mqttClient.IsConnected()) mqttClient.Publish("gesture/proceed", "triggerEvent");
        Debug.Log("Proceed gesture sent");
    }

    public void SendCautionGesture()
    {
        if (!enabled) return;
        // Send the start gesture message
        if (mqttClient.IsConnected()) mqttClient.Publish("gesture/caution", "triggerEvent");
        Debug.Log("Caution gesture sent");
    }
}
