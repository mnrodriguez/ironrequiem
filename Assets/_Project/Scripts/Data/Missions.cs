using UnityEngine;

namespace IronRequiem
{
    public class MissionDef
    {
        public string Codename;
        public string Location;
        public string Briefing;
        public int KillTarget;
        public int MaxAlive;
        public float SpawnInterval;
        public float WalkerChance;
        public float EnemyScale;
        public bool IsFinal;
        public Color Sky;
        public Color Sun;
        public int RuinCount;
        public int Seed;
    }

    public static class MissionDatabase
    {
        public static readonly MissionDef[] All =
        {
            new MissionDef
            {
                Codename = "FIRST LIGHT", Location = "Ward 9 Evacuation Line",
                Briefing = "The invaders came down eleven days ago. The last transport columns are leaving Ward 9 for the mountain shelters. Hold the line until the convoy is clear, then fall back to the extraction beacon.",
                KillTarget = 10, MaxAlive = 5, SpawnInterval = 2.6f, WalkerChance = 0.15f, EnemyScale = 1f,
                Sky = new Color(0.42f, 0.47f, 0.55f), Sun = new Color(1f, 0.93f, 0.82f), RuinCount = 26, Seed = 11
            },
            new MissionDef
            {
                Codename = "ASHFALL", Location = "Halvard Refinery",
                Briefing = "Their drones have nested in the refinery stacks. Without fuel, the shelters freeze before spring. Burn the nest out. Whatever burns with it is acceptable loss.",
                KillTarget = 16, MaxAlive = 7, SpawnInterval = 2.2f, WalkerChance = 0.25f, EnemyScale = 1.1f,
                Sky = new Color(0.45f, 0.36f, 0.30f), Sun = new Color(1f, 0.72f, 0.5f), RuinCount = 32, Seed = 23
            },
            new MissionDef
            {
                Codename = "GLASS ORCHARD", Location = "Lumen Greenhouse District",
                Briefing = "The greenhouses of Lumen fed half the continent. The enemy is harvesting them now. Command orders the district denied. Nothing in Lumen is to be left standing that they could use.",
                KillTarget = 22, MaxAlive = 8, SpawnInterval = 1.9f, WalkerChance = 0.35f, EnemyScale = 1.25f,
                Sky = new Color(0.30f, 0.34f, 0.30f), Sun = new Color(0.85f, 0.95f, 0.8f), RuinCount = 36, Seed = 37
            },
            new MissionDef
            {
                Codename = "IRON LITANY", Location = "Cathedral Ridge",
                Briefing = "Bastion Company died on the ridge. Their mechs are still standing up there, empty. Do not stop to look inside them. Kill everything that moves.",
                KillTarget = 28, MaxAlive = 10, SpawnInterval = 1.6f, WalkerChance = 0.45f, EnemyScale = 1.4f,
                Sky = new Color(0.25f, 0.22f, 0.26f), Sun = new Color(0.8f, 0.7f, 0.9f), RuinCount = 40, Seed = 41
            },
            new MissionDef
            {
                Codename = "BLACK TIDE", Location = "The Southern Coast",
                Briefing = "The mothership has come down over the sea. Its landing fleet is pouring ashore. There are no reinforcements and no rotation. There is only you.",
                KillTarget = 34, MaxAlive = 12, SpawnInterval = 1.3f, WalkerChance = 0.5f, EnemyScale = 1.6f,
                Sky = new Color(0.24f, 0.12f, 0.10f), Sun = new Color(1f, 0.45f, 0.3f), RuinCount = 34, Seed = 53
            },
            new MissionDef
            {
                Codename = "REQUIEM", Location = "The Citadel (Mothership)",
                Briefing = "Your reactor has been modified. It will not shut down. A carrier drone will drop you inside the citadel walls. Destroy the three shield pylons and carry the reactor into the core. There is no extraction.",
                KillTarget = 0, MaxAlive = 12, SpawnInterval = 1.4f, WalkerChance = 0.55f, EnemyScale = 1.8f,
                IsFinal = true,
                Sky = new Color(0.08f, 0.04f, 0.06f), Sun = new Color(1f, 0.3f, 0.25f), RuinCount = 18, Seed = 99
            },
        };

        public static int FinalIndex => All.Length - 1;

        public static MissionDef Get(int index) => All[Mathf.Clamp(index, 0, All.Length - 1)];
    }
}
