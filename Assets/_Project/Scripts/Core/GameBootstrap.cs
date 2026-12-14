using UnityEngine;

namespace IronRequiem
{
    /// <summary>
    /// Starts the game in any scene. The Main scene has one of these, but pressing Play
    /// in an empty scene also works thanks to the RuntimeInitializeOnLoadMethod hook.
    /// </summary>
    public class GameBootstrap : MonoBehaviour
    {
        void Awake() => Ensure();

        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.AfterSceneLoad)]
        static void AutoBoot() => Ensure();

        public static void Ensure()
        {
            if (GameManager.Instance != null) return;
            if (FindAnyObjectByType<GameManager>() != null) return;
            new GameObject("Iron Requiem").AddComponent<GameManager>();
        }
    }
}
