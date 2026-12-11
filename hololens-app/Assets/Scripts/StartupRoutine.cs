using System.Collections;
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.XR.Interaction.Toolkit; // XR Toolkit namespace

public class StartupRoutine : MonoBehaviour
{
    void Start()
    {
        // Disable UI elements
        DisableUI();

        // Disable all Hand Ray Interactors
        /* DisableHandRays(); */
    }

    void DisableUI()
    {
        GameObject calibrateDialog = GameObject.Find("CalibrateOptionsDialog");
        if (calibrateDialog) calibrateDialog.SetActive(false);

        GameObject manualCalibrateDialog = GameObject.Find("ManualCalibrateDialog");
        if (manualCalibrateDialog) manualCalibrateDialog.SetActive(false);

        GameObject settingsCanvas = GameObject.Find("SettingsCanvas");
        if (settingsCanvas) settingsCanvas.SetActive(false);

        GameObject handMenu = GameObject.Find("HandMenu/MenuContent-Canvas");
        if (handMenu) handMenu.SetActive(false);
    }

    void DisableHandRays()
    {
        // Find and disable all XR Ray Interactors (hand rays)
        XRRayInteractor[] handRayInteractors = FindObjectsOfType<XRRayInteractor>();
        foreach (var handRay in handRayInteractors)
        {
            handRay.gameObject.SetActive(false);
        }
    }
}
