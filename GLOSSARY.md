# Frame order

Each input video supplies the images needed to reconstruct its chronology.

## Language

**Frame**

One image from the input video, identified by its filename. Two files with identical pixels are still two frames.

**Original order**

The sequence in which the **frames** appeared in the source video.

**Predicted order**

A proposed reconstruction of the **original order** that includes each **frame** exactly once.

**Fragment**

A partial sequence of **frames** whose internal order has been proposed while its position in the **predicted order** is still open.

**Candidate continuation**

A proposed next **frame** considered in the context of the preceding two **frames**.

**Motion score**

An assessment of how smoothly the observed motion continues across a **candidate continuation** and its two preceding **frames**.

**Observation confidence**

An assessment of how much the available motion evidence supports the **motion score**. A clearly observed change of direction can have high observation confidence.
