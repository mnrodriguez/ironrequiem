using System.Collections.Generic;

namespace IronRequiem
{
    /// <summary>One cybernetic replacement part. Every implant costs humanity.</summary>
    public class Implant
    {
        public int Id;
        public string Name;
        public string Description;
        public float HumanityCost;
        public float Armor;
        public float Speed;
        public float Damage;
        public float FireRate;
        public float BoostFuel;

        public string StatLine()
        {
            var parts = new List<string>();
            if (Armor != 0) parts.Add($"+{Armor:0} ARMOR");
            if (Speed != 0) parts.Add($"+{Speed:0.#} SPEED");
            if (Damage != 0) parts.Add($"+{Damage:0.#} DAMAGE");
            if (FireRate != 0) parts.Add($"+{FireRate:0.#} FIRE RATE");
            if (BoostFuel != 0) parts.Add($"+{BoostFuel:0} BOOST");
            return string.Join("   ", parts);
        }
    }

    /// <summary>A part of the pilot's body. Organs are replaced in order, from the edges inward.</summary>
    public class Organ
    {
        public string Name;
        public string Injury;
        public Implant[] Options;
    }

    public static class ImplantDatabase
    {
        public static readonly List<Organ> Organs = new List<Organ>();
        static readonly Dictionary<int, Implant> byId = new Dictionary<int, Implant>();

        /// <summary>Used once every organ is already metal.</summary>
        public static readonly Implant Redundancy = new Implant
        {
            Id = 1000, Name = "Redundant Plating",
            Description = "There is nothing left to replace. They bolt on more.",
            HumanityCost = 6, Armor = 10
        };

        static ImplantDatabase()
        {
            Add("LEFT HAND", "Three fingers crushed against the cockpit frame.",
                Make("Servo Grip", "Hydraulic fingers. They never tremble.", 4, fireRate: 0.6f),
                Make("Ferro Knuckles", "A fist that can dent hull plating.", 4, armor: 10));
            Add("RIGHT ARM", "Shoulder torn from the socket by recoil.",
                Make("Recoil Brace", "A steel strut fused along the humerus.", 5, damage: 2),
                Make("Hydraulic Shoulder", "Pistons where tendons used to be.", 5, armor: 15));
            Add("LEGS", "Both femurs shattered in the cockpit crumple zone.",
                Make("Piston Femurs", "Faster on the pedals than any human leg.", 6, speed: 0.8f),
                Make("Shock Tibiae", "Gel-filled shins that soak up landings.", 6, armor: 10, boostFuel: 15));
            Add("RIBS", "Chest cavity collapsed under a direct hit.",
                Make("Titanium Cage", "A ribcage that will outlast the pilot.", 7, armor: 25),
                Make("Coolant Lattice", "Pipes threaded through the chest to vent reactor heat.", 7, fireRate: 0.8f));
            Add("LUNGS", "Lungs scorched by burning coolant.",
                Make("Filter Bellows", "Breathes smoke like clean air.", 8, speed: 0.6f, armor: 10),
                Make("Oxygen Reservoir", "Holds a breath for an hour.", 8, boostFuel: 30));
            Add("EYES", "Retinas burned out by a reactor flash.",
                Make("Targeting Optics", "Sees heat, range and weak points. Not faces.", 9, damage: 3),
                Make("Threat Lenses", "Everything that moves is outlined in red.", 9, fireRate: 1f));
            Add("SPINE", "Vertebrae fractured from T4 to L2.",
                Make("Neural Spine Bus", "Direct link to the mech. Reflexes at machine speed.", 10, speed: 1f),
                Make("Reactor Tap", "Draws power straight from the mech's core.", 10, damage: 4));
            Add("HEART", "Cardiac arrest during extraction. Revived twice.",
                Make("Pump Unit Mk.IV", "Steady. Silent. It does not race anymore.", 12, armor: 40),
                Make("Combat Metronome", "A heart that beats in time with the cannons.", 12, fireRate: 1.5f));
            Add("VOICE", "Larynx crushed by the harness.",
                Make("Vox Module", "A flat synthetic voice. Orders only.", 9, damage: 3, armor: 10),
                Make("Silence", "They don't replace it. Nobody needs him to talk.", 7, boostFuel: 20));
            Add("LIMBIC SYSTEM", "Neural trauma. Recurring panic during combat.",
                Make("Fear Dampener", "No panic. No hesitation. No fear of anything.", 15, damage: 5, fireRate: 1f),
                Make("Grief Governor", "Grief is capped at an operational level.", 15, armor: 30, speed: 0.5f));
            Add("MEMORY CORTEX", "Hippocampal bleed. Memory loss expected.",
                Make("Memory Compression", "Old memories archived to make room for targeting data.", 20, damage: 6),
                Make("Archive Purge", "Everything before the war is deleted. Faster that way.", 20, armor: 20, speed: 0.5f, fireRate: 0.5f));

            byId[Redundancy.Id] = Redundancy;
        }

        static int nextId;

        static Implant Make(string name, string desc, float cost, float armor = 0, float speed = 0,
            float damage = 0, float fireRate = 0, float boostFuel = 0)
        {
            var imp = new Implant
            {
                Id = nextId++, Name = name, Description = desc, HumanityCost = cost,
                Armor = armor, Speed = speed, Damage = damage, FireRate = fireRate, BoostFuel = boostFuel
            };
            byId[imp.Id] = imp;
            return imp;
        }

        static void Add(string name, string injury, params Implant[] options)
        {
            Organs.Add(new Organ { Name = name, Injury = injury, Options = options });
        }

        public static Implant Get(int id) => byId.TryGetValue(id, out var imp) ? imp : null;
    }
}
