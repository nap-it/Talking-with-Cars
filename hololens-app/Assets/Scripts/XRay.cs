using System;
using System.Collections;
using System.Collections.Generic;
using UnityEngine;
using TMPro;
using M2MqttUnity.Examples;


public class XRay : MonoBehaviour
{
    private bool enabled = true;
    public GameObject car;
    private GameObject carInstance;
    private Coroutine destroyCoroutine;
    private double vamLatitude = 0.0;
    private double vamLongitude = 0.0;
    private double camLatitude = 0.0;
    private double camLongitude = 0.0;
    private float camHeading = 0f;
    private float cameraBearing = 0f;
    private float cameraBearingOffset = -1f;
    private bool isInstantiated = false;
    
    void Start()
    {
        // SetVAMCoordinates(40.634839, -8.660319);
        vamLatitude = 40.634839;
        vamLongitude = -8.660319;
        // SetCAMCoordinates(40.634863, -8.660447);
        SetHeading(300);
    }

    
    void Update()
    {
         // Don't send the messages if it's not enabled
        if (!enabled) return;

        float camera_heading = 0f;

        if (cameraBearingOffset != -1f)
        {
            camera_heading = (Camera.main.transform.rotation.eulerAngles.y + cameraBearingOffset + 360) % 360;
            cameraBearing = camera_heading;
            // Debug.Log("Camera Heading: " + camera_heading);
        }
        DisplayXRay();
    }

    public void SystemToggle()
    {
        enabled = !enabled;
        if (!enabled) DestroyNow();
        Debug.Log("X-Ray System Enabled: " + enabled);
    }

    public void DisplayXRay()
    {
        // Don't display the warning system if it's not enabled
        if (!enabled) return;

        // Stop the coroutine that destroys the warning system 
        if (destroyCoroutine != null) StopCoroutine(destroyCoroutine);

        Debug.Log("VAM Latitude: " + vamLatitude + ", VAM Longitude: " + vamLongitude);
        Debug.Log("CAM Latitude: " + camLatitude + ", CAM Longitude: " + camLongitude + ", CAM Heading: " + camHeading);

        cameraBearing = (Camera.main.transform.rotation.eulerAngles.y + cameraBearingOffset + 360) % 360;
        // Debug.Log("Camera Bearing: " + cameraBearing);

        // Instantiate the warning system only if it hasn't been instantiated before
        if (!isInstantiated)
        {
            // Instantiate the car GameObject for XRay
            carInstance = Instantiate(car);
            // Calculate carInstace position in reference to the camera based on latitude and longitude of the camera and the car
            carInstance.transform.position = CalculatePositionBasedOnLatLong(vamLatitude, vamLongitude, camLatitude, camLongitude);
            carInstance.SetActive(true);
            isInstantiated = true;
        }
        else
        {
            // Calculate carInstace position in reference to the camera based on latitude and longitude of the camera and the car
            carInstance.transform.position = CalculatePositionBasedOnLatLong(vamLatitude, vamLongitude, camLatitude, camLongitude);
        }

        // Calculate the relative heading
        float relativeHeading = (camHeading - cameraBearing + 360) % 360;
        // Debug.Log("Relative Heading: " + relativeHeading);

        carInstance.transform.position = new Vector3(carInstance.transform.position.x, 0, carInstance.transform.position.z);
        carInstance.transform.rotation = Quaternion.Euler(carInstance.transform.rotation.x, 260, carInstance.transform.rotation.z);

        // Start the coroutine to destroy the warning system after a delay
        // destroyCoroutine = StartCoroutine(DestroyAfterDelay());
    }

    private Vector3 CalculatePositionBasedOnLatLong(double vamLat, double vamLon, double camLat, double camLon)
    {
        float distance = CalculateDistance(vamLat, vamLon, camLat, camLon);
        float bearing = CalculateBearing(vamLat, vamLon, camLat, camLon);

        GameObject mrCamera = GameObject.Find("MRTK XR Rig/Camera Offset/Main Camera");
        cameraBearing = (mrCamera.transform.rotation.eulerAngles.y + cameraBearingOffset + 360) % 360;
        // Adjust bearing based on the compass bearing
        float adjustedBearing = bearing - cameraBearing;
        adjustedBearing = (adjustedBearing + 360) % 360; // Normalize bearing

        // Assuming a scale of 1 Unity unit = 1 meter for simplicity
        // Convert distance and bearing to Unity world coordinates
        // North is along the z-axis and east is along the x-axis
        /*
        Vector3 position = new Vector3(
            distance * Mathf.Sin(adjustedBearing * Mathf.Deg2Rad),  // x-coordinate
            0,                                                      // y-coordinate (altitude not considered)
            distance * Mathf.Cos(adjustedBearing * Mathf.Deg2Rad)   // z-coordinate
        );
        */

        Vector3 position = Quaternion.Euler(0, adjustedBearing, 0) * Vector3.forward * distance;
        position = mrCamera.transform.TransformPoint(position);

        Debug.Log("Distance: " + distance + ", Car Bearing: " + bearing + ", Adjusted Bearing: " + adjustedBearing + ", Position: " + position);

        return position;
    }

    private float CalculateDistance(double lat1, double lon1, double lat2, double lon2)
    {
        const float R = 6371e3f; // Radius of the Earth in meters
        double phi1 = lat1 * Math.PI / 180.0;
        double phi2 = lat2 * Math.PI / 180.0;
        double deltaPhi = (lat2 - lat1) * Math.PI / 180.0;
        double deltaLambda = (lon2 - lon1) * Math.PI / 180.0;

        // Haversine formula to calculate distance
        double a = Math.Sin(deltaPhi / 2) * Math.Sin(deltaPhi / 2) +
                Math.Cos(phi1) * Math.Cos(phi2) *
                Math.Sin(deltaLambda / 2) * Math.Sin(deltaLambda / 2);
        double c = 2 * Math.Atan2(Math.Sqrt(a), Math.Sqrt(1 - a));
        float distance = (float)(R * c); // Distance in meters

        return distance;
    }

    public void SetVAMCoordinates(double latitude, double longitude)
    {
        // vamLatitude = latitude;
        // vamLongitude = longitude;
    }

    public void SetCAMCoordinates(double latitude, double longitude)
    {
        camLatitude = latitude;
        camLongitude = longitude;
    }

    public void SetCAMHeading(float heading)
    {
        camHeading = heading;
    }

    public void SetHeading(float heading)
    {
        Debug.Log("Heading: " + heading);
        // Set an offset for the Main Camera Rotation Y based on my current Heading
        cameraBearingOffset = heading - Camera.main.transform.rotation.eulerAngles.y;

        System.Diagnostics.StackTrace stackTrace = new System.Diagnostics.StackTrace();
        Debug.Log("Stack Trace: " + stackTrace.ToString());
    }

    public float GetHeading()
    {
        return cameraBearing;
    }

    // Calculates the geographical heading or bearing from point A to point B.
    public static float CalculateBearing(double pointALat, double pointALong, double pointBLat, double pointBLong)
    {
        //Debug.Log("pointALat: " + pointALat + ", pointALong: " + pointALong + ", pointBLat: " + pointBLat + ", pointBLong: " + pointBLong);
        double lat1 = pointALat * Math.PI / 180.0;
        double lon1 = pointALong * Math.PI / 180.0;
        double lat2 = pointBLat * Math.PI / 180.0;
        double lon2 = pointBLong * Math.PI / 180.0;

        double dLon = lon2 - lon1;
        double y = Math.Sin(dLon) * Math.Cos(lat2);
        double x = Math.Cos(lat1) * Math.Sin(lat2) - Math.Sin(lat1) * Math.Cos(lat2) * Math.Cos(dLon);
        double bearing = Math.Atan2(y, x) * 180.0 / Math.PI;

        return (float) (bearing + 360) % 360;
    }

    private IEnumerator DestroyAfterDelay()
    {
        // if (isDemo) yield return new WaitForSeconds(5f);
        yield return new WaitForSeconds(1.5f);
        if (carInstance != null)
        {
            Destroy(carInstance);
        }
        isInstantiated = false;
    }

    private void DestroyNow()
    {
        if (carInstance != null)
        {
            Destroy(carInstance);
        }
        isInstantiated = false;
    }
}
