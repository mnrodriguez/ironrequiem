namespace IronRequiem
{
    /// <summary>All story text that changes with the pilot's humanity.</summary>
    public static class Narrative
    {
        // Indexed by PilotState.Tier (0 = machine ... 4 = human).
        static readonly string[] MedicalNotes =
        {
            "Medical: No emotional response recorded. Subject refers to itself as \"the unit\".",
            "Medical: Flat affect. Eats when ordered. Has stopped asking about the shelters.",
            "Medical: Irritable, hostile toward staff. Volunteers for every sortie.",
            "Medical: Sleeps poorly. Wakes calling a name. Still asks about home.",
            "Medical: Pilot responsive and in good spirits. Writes letters before every launch.",
        };

        static readonly string[][] PilotLogs =
        {
            new[]
            {
                "LOG: Objective status requested. No other input.",
                "LOG: Pain receptors offline. Efficiency up 12 percent.",
                "LOG: The unit is ready. Send the unit.",
            },
            new[]
            {
                "LOG: I tried to remember my mother's face tonight. I got a targeting grid.",
                "LOG: The mechanics don't look at me anymore. I don't blame them.",
                "LOG: I don't feel the cold. I don't feel much of anything.",
            },
            new[]
            {
                "LOG: They took everything. I'm going to take it back from them, one machine at a time.",
                "LOG: Stop telling me to rest. Rest is for people who have something to go home to.",
                "LOG: I counted the dead in Lumen. Then I stopped counting and started hating.",
            },
            new[]
            {
                "LOG: Bit down so hard on the strap I cracked a tooth. They replaced that too.",
                "LOG: I keep reaching for my hand when I wake up. It's still there. It just isn't mine.",
                "LOG: Wrote to Elena again. Didn't send it. What would I even say?",
            },
            new[]
            {
                "LOG: Convoy made it out. Kids were waving at the mech. I waved back.",
                "LOG: Doc says it's just a hand. I'm still me. I'm still me.",
                "LOG: When this is over I'm going to sleep for a week and never see a hangar again.",
            },
        };

        public static string MedicalNote(int tier) => MedicalNotes[Clamp(tier)];

        public static string PilotLog(PilotState pilot)
        {
            var logs = PilotLogs[Clamp(pilot.Tier)];
            return logs[(pilot.Implants.Count + pilot.MissionIndex) % logs.Length];
        }

        public static string HeartRate(PilotState pilot)
        {
            switch (pilot.Tier)
            {
                case 4: return "HEART 92 BPM";
                case 3: return "HEART 118 BPM";
                case 2: return "HEART 140 BPM";
                case 1: return "HEART 60 BPM (REGULATED)";
                default: return "HEART: N/A";
            }
        }

        public const string MachineTakeover =
            "There is nothing left to send home. Command authorizes Operation REQUIEM.";

        public static string[] Ending(PilotState pilot)
        {
            bool remembers = pilot.Humanity > 15f;
            return new[]
            {
                "The reactor climbs past the red line.",
                "The citadel's walls glow, then buckle.",
                remembers
                    ? "Somewhere under the metal, something still remembers rain on a tin roof."
                    : "No memory answers. Only the count. Three. Two. One.",
                "Then white heat, and the night turns to day.",
                "The mothership falls burning into the sea.",
                remembers ? "They never found enough of him to bury." : "Unit lost. Objective complete.",
            };
        }

        static int Clamp(int tier) => tier < 0 ? 0 : tier > 4 ? 4 : tier;
    }
}
