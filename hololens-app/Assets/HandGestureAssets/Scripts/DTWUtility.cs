using System.Collections.Generic;
using UnityEngine;

public static class DTWUtility
{
    /// <summary>
    /// Computes the DTW distance between two sequences of HandFrame data.
    /// The distance between two frames is the sum of distances for each joint.
    /// </summary>
    public static float ComputeDTWDistance(List<HandFrame> sequenceA, List<HandFrame> sequenceB)
    {
        int n = sequenceA.Count;
        int m = sequenceB.Count;
        float[,] dtw = new float[n + 1, m + 1];

        // Initialize the DTW matrix with infinity.
        for (int i = 0; i <= n; i++)
        {
            for (int j = 0; j <= m; j++)
            {
                dtw[i, j] = float.PositiveInfinity;
            }
        }
        dtw[0, 0] = 0;

        for (int i = 1; i <= n; i++)
        {
            for (int j = 1; j <= m; j++)
            {
                float cost = FrameDistance(sequenceA[i - 1], sequenceB[j - 1]);
                dtw[i, j] = cost + Mathf.Min(dtw[i - 1, j],    // Insertion
                                             dtw[i, j - 1],    // Deletion
                                             dtw[i - 1, j - 1]); // Match
            }
        }
        return dtw[n, m];
    }

    /// <summary>
    /// Computes the distance between two HandFrames by averaging the distances
    /// between corresponding joint positions.
    /// </summary>
    private static float FrameDistance(HandFrame frameA, HandFrame frameB)
    {
        if(frameA.jointPositions.Count != frameB.jointPositions.Count)
            return float.PositiveInfinity; // Cannot compare if counts differ.

        float sum = 0f;
        for (int i = 0; i < frameA.jointPositions.Count; i++)
        {
            sum += Vector3.Distance(frameA.jointPositions[i], frameB.jointPositions[i]);
        }
        return sum / frameA.jointPositions.Count;
    }
}
