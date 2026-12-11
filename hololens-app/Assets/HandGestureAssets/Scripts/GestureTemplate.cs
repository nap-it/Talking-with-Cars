using UnityEngine;
using System.Collections.Generic;

[CreateAssetMenu(menuName = "Gesture/Template")]
public class GestureTemplate : ScriptableObject
{
    public List<HandFrame> frames = new List<HandFrame>();
    public float dtwThreshold = 1.0f;    // Adjust based on testing
    public string gestureName = "New Gesture"; // Name of the gesture for debuggubg in code
}
