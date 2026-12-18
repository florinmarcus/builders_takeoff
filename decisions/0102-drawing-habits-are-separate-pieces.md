# 0102. Drawing habits are separate pieces, switched on by evidence

Date: 2026-12-18. Status: **proposed** (Florin agreed the layering, 18 Dec; the manager accepts). Brief W1.177.

A drawing habit (a floor pattern, a window frame drawn as lines) is one file in `bim/reader/habits/`, applied only
where its evidence is found; the core (bands, ring, walk, corners) reads band geometry only and changes rarely. So a
fix for one firm's habit cannot move a drawing without it: a window-frame fix for F-009 in the resolver moved F-008.

Design: [bim-reader.md, layers](../architecture/design/bim-reader.md#layers-the-core-apart-from-drawing-habits-w1177);
gates: [testing.md, the isolation gates](../architecture/design/testing.md#the-isolation-gates). Builds on ADR 0099
(design for variation) and 0100 (no fix without a failing flavour).
