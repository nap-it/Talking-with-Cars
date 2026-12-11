# Study protocol

## Design

Twenty participants experienced three configurations during a pedestrian crossing encounter with a physical autonomous vehicle (AV). Every participant wore the headset in every condition. Condition order was randomized according to the study description; an assignment log is not available in the response exports.

| Condition | Headset feedback | Participant action | Vehicle behavior |
| --- | --- | --- | --- |
| No AR | No AR feedback | Cross when confident and safe | Yielding at a randomized distance, 5–15 m |
| AR | Approach notification and tone, with visual yielding feedback | Cross when confident and safe | Yielding at a randomized distance, 5–15 m |
| Voice | AR notifications and tone, with visual yielding feedback | Request a stop by speaking after the approach notification; cross when confident and safe | Execute the requested stopping maneuver |

The approach notification was triggered at 18 m in the AR and Voice conditions. Voice extended the AR configuration. There was no voice-only condition.

## Apparatus and setting

The experiment used an outdoor restricted road with a marked crosswalk and no unrelated traffic. The vehicle was a PIXKIT 2.0 autonomous driving development platform with vehicle communication hardware. It approached along an approximately 25 m segment at about 10 km/h.

Participants wore a Microsoft HoloLens 2 and carried computing and communication equipment. Headset brightness was set to maximum for outdoor visibility. A stationary wide-angle camera recorded the encounter. An experimenter coordinated the pedestrian task. A safety operator could override the vehicle and initiate an emergency stop.

## Administration sequence

1. Brief the participant on the system and crossing tasks. Explain that participation may be discontinued. Seek consent for video recording.
2. Assign the participant a study code. Administer the pre-study questionnaire.
3. Fit the headset and explain the current condition. Retain the headset in No AR.
4. Position the participant on the sidewalk. The coordinating experimenter gives the signal for the crossing task.
5. Instruct the participant to cross as they normally would, only when they feel confident and safe.
6. In Voice, explain that a spoken stop request is possible after the approaching notification. Example phrases used in the study were “Car, stop”, “Please, car stop”, and “Hey car, stop, stop”.
7. Conduct the crossing encounter. The AV remains responsible for executing its maneuver; the safety operator remains able to intervene.
8. After each condition, administer that condition's questionnaire on a smartphone.
9. Repeat for all three conditions. At the end, administer the post-study questionnaire with four open-ended questions and the headset-disturbance item.

This sequence is a protocol description derived from the study methods. The original verbatim experimenter briefing is not present in the available records. The response exports contain one analyzed record per participant and condition; the interview responses can also refer to repeat attempts.

## Behavioral annotation

| Event | Definition |
| --- | --- |
| Looking start | Start of the annotated interval during which the participant was oriented toward the vehicle |
| Looking end | End of that interval |
| Vehicle standstill | Vehicle completely stopped |
| First foot lift | First foot left the ground to initiate crossing |
| Crossing start | Start event stored for crossing duration; matches first foot lift in these records |
| Crossing end | Last foot passed the opposite curb at the end of the crosswalk |

Head orientation was used as a proxy for looking; this is not eye-tracking data. The single start/end pair does not provide a frame-by-frame gaze trace or the number of looks.

The looking interval is end minus start. Standstill-to-crossing is first foot lift minus vehicle standstill; negative values indicate initiation before the vehicle fully stopped. Crossing duration is crossing end minus crossing start. Relative event fields and the timebase are described in the data dictionary.

Vehicle braking-onset distance and participant request distance are distinct events. In No AR and AR, the recorded distance is the vehicle's braking-onset field; in Voice, both that field and a participant request-distance field are available. These source labels are retained even where the manuscript describes stopping distance more broadly.
