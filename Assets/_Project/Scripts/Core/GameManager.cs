using UnityEngine;

namespace IronRequiem
{
    public enum GameState { Title, Briefing, Mission, Surgery, Ending }

    /// <summary>
    /// The campaign loop: briefing -> mission -> maintenance bay (forced implants) -> briefing ...
    /// until the final run on the mothership.
    /// </summary>
    public class GameManager : MonoBehaviour
    {
        public static GameManager Instance { get; private set; }

        // Play mode starts without a domain reload: drop the last run's instance.
        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.SubsystemRegistration)]
        static void ResetStatics() => Instance = null;

        public GameState State { get; private set; } = GameState.Title;
        public PilotState Pilot { get; private set; }
        public MissionController Mission { get; private set; }
        public Atmosphere Atmos { get; private set; }

        // Maintenance bay state.
        public int PendingPatches { get; private set; }
        public bool LastMissionFailed { get; private set; }
        public float LastDamageFraction { get; private set; }
        public string LastLog { get; private set; }
        public bool MachineTakeover { get; private set; }

        public float StateTime { get; private set; }

        void Awake()
        {
            if (Instance != null && Instance != this) { Destroy(gameObject); return; }
            Instance = this;
            DontDestroyOnLoad(gameObject);

            Application.targetFrameRate = 60;
            Screen.sleepTimeout = SleepTimeout.NeverSleep;

            Atmos = gameObject.AddComponent<Atmosphere>();
            gameObject.AddComponent<GameUI>();
            Pilot = PilotState.HasSave ? PilotState.Load() : new PilotState();
            SetState(GameState.Title);
        }

        void Update() => StateTime += Time.unscaledDeltaTime;

        void SetState(GameState s)
        {
            State = s;
            StateTime = 0f;
            if (s != GameState.Mission) Atmos.ApplyMenu(Pilot != null ? Pilot.Humanity : 100f);
        }

        public void NewGame()
        {
            PilotState.ClearSave();
            Pilot = new PilotState();
            SetState(GameState.Briefing);
        }

        public void ContinueGame()
        {
            Pilot = PilotState.Load();
            SetState(GameState.Briefing);
        }

        public MissionDef CurrentMission => MissionDatabase.Get(Pilot.MissionIndex);

        public void Launch()
        {
            MechInput.Reset();
            var go = new GameObject("Mission");
            Mission = go.AddComponent<MissionController>();
            SetState(GameState.Mission);
            Mission.Begin(CurrentMission, Pilot, this);
        }

        public void OnMissionEnded(bool success, float damageFraction)
        {
            bool wasFinal = CurrentMission.IsFinal;
            if (Mission != null) Destroy(Mission.gameObject);
            Mission = null;

            if (wasFinal && success)
            {
                PilotState.ClearSave();
                SetState(GameState.Ending);
                return;
            }

            LastMissionFailed = !success;
            LastDamageFraction = damageFraction;
            if (success) Pilot.MissionIndex++;
            else Pilot.Deaths++;

            // There is always something to fix. Heavy damage means more metal.
            PendingPatches = success ? Mathf.Clamp(1 + Mathf.FloorToInt(damageFraction * 2.5f), 1, 3) : 3;
            LastLog = null;
            MachineTakeover = false;
            SetState(GameState.Surgery);
        }

        public void ChooseImplant(Implant implant)
        {
            if (PendingPatches <= 0) return;
            Pilot.Install(implant);
            PendingPatches--;
            Atmos.ApplyMenu(Pilot.Humanity);
            if (PendingPatches > 0) return;

            LastLog = Narrative.PilotLog(Pilot);
            if (Pilot.Humanity <= 0f && Pilot.MissionIndex < MissionDatabase.FinalIndex)
            {
                Pilot.MissionIndex = MissionDatabase.FinalIndex;
                MachineTakeover = true;
            }
            Pilot.Save();
        }

        public void LeaveSurgery() => SetState(GameState.Briefing);

        public void ReturnToTitle()
        {
            if (Mission != null) Destroy(Mission.gameObject);
            Mission = null;
            Pilot = PilotState.HasSave ? PilotState.Load() : new PilotState();
            SetState(GameState.Title);
        }
    }
}
