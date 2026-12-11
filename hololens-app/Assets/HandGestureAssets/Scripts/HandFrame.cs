using System.Collections.Generic;
using UnityEngine;

[System.Serializable]
public class HandFrame
{
    // The joint positions are stored in a predetermined order.
    // For consistency, we always record the palm first.
    public List<Vector3> jointPositions = new List<Vector3>();
}
