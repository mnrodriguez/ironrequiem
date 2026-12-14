using System;
using System.Collections.Generic;
using UnityEngine;

namespace IronRequiem
{
    public struct PilotStats
    {
        public float MaxArmor;
        public float Speed;
        public float Damage;
        public float FireRate;
        public float BoostFuel;
    }

    /// <summary>Everything that persists between missions. Saved to PlayerPrefs as JSON.</summary>
    [Serializable]
    public class PilotState
    {
        const string SaveKey = "IronRequiem.Save.v1";

        public float Humanity = 100f;
        public int MissionIndex;
        public int NextOrgan;
        public int Deaths;
        public List<int> Implants = new List<int>();

        public PilotStats Stats
        {
            get
            {
                var s = new PilotStats { MaxArmor = 100f, Speed = 7f, Damage = 8f, FireRate = 4f, BoostFuel = 100f };
                foreach (var id in Implants)
                {
                    var imp = ImplantDatabase.Get(id);
                    if (imp == null) continue;
                    s.MaxArmor += imp.Armor;
                    s.Speed += imp.Speed;
                    s.Damage += imp.Damage;
                    s.FireRate += imp.FireRate;
                    s.BoostFuel += imp.BoostFuel;
                }
                return s;
            }
        }

        /// <summary>0 = machine, 4 = still human.</summary>
        public int Tier => Humanity >= 80 ? 4 : Humanity >= 60 ? 3 : Humanity >= 40 ? 2 : Humanity >= 20 ? 1 : 0;

        public static readonly string[] TierNames = { "MACHINE", "HOLLOW", "BITTER", "SCARRED", "HUMAN" };
        public string TierName => TierNames[Tier];

        public bool AllOrgansReplaced => NextOrgan >= ImplantDatabase.Organs.Count;

        public Organ CurrentOrgan => AllOrgansReplaced ? null : ImplantDatabase.Organs[NextOrgan];

        public void Install(Implant implant)
        {
            Implants.Add(implant.Id);
            Humanity = Mathf.Max(0f, Humanity - implant.HumanityCost);
            if (implant != ImplantDatabase.Redundancy) NextOrgan++;
        }

        public void Save()
        {
            PlayerPrefs.SetString(SaveKey, JsonUtility.ToJson(this));
            PlayerPrefs.Save();
        }

        public static bool HasSave => PlayerPrefs.HasKey(SaveKey);

        public static PilotState Load()
        {
            if (!HasSave) return new PilotState();
            try { return JsonUtility.FromJson<PilotState>(PlayerPrefs.GetString(SaveKey)) ?? new PilotState(); }
            catch (Exception) { return new PilotState(); }
        }

        public static void ClearSave()
        {
            PlayerPrefs.DeleteKey(SaveKey);
            PlayerPrefs.Save();
        }
    }
}
