using UnityEngine;

namespace IronRequiem
{
    /// <summary>
    /// Prototype UI drawn with IMGUI so it needs no prefabs or scene setup.
    /// Everything is laid out on a virtual canvas 1080 units tall.
    /// </summary>
    public class GameUI : MonoBehaviour
    {
        const float H = 1080f;
        float scale, W;
        GameManager gm;

        GUIStyle titleStyle, headerStyle, bodyStyle, smallStyle, buttonStyle, centerStyle, logStyle;
        static readonly Color Accent = new Color(0.86f, 0.28f, 0.16f);
        static readonly Color Panel = new Color(0f, 0f, 0f, 0.55f);
        static readonly Color Dim = new Color(0.65f, 0.65f, 0.68f);
        static readonly Color Bone = new Color(0.92f, 0.9f, 0.86f);

        void Awake()
        {
            gm = GetComponent<GameManager>();
            useGUILayout = false;
        }

        void InitStyles()
        {
            if (titleStyle != null) return;
            titleStyle = new GUIStyle(GUI.skin.label) { fontSize = 120, fontStyle = FontStyle.Bold, alignment = TextAnchor.MiddleCenter };
            headerStyle = new GUIStyle(GUI.skin.label) { fontSize = 60, fontStyle = FontStyle.Bold, alignment = TextAnchor.UpperLeft };
            bodyStyle = new GUIStyle(GUI.skin.label) { fontSize = 32, wordWrap = true, alignment = TextAnchor.UpperLeft };
            smallStyle = new GUIStyle(GUI.skin.label) { fontSize = 26, wordWrap = true, alignment = TextAnchor.UpperLeft };
            centerStyle = new GUIStyle(bodyStyle) { alignment = TextAnchor.MiddleCenter };
            logStyle = new GUIStyle(bodyStyle) { fontStyle = FontStyle.Italic, fontSize = 34 };
            buttonStyle = new GUIStyle(GUI.skin.label) { fontSize = 38, fontStyle = FontStyle.Bold, alignment = TextAnchor.MiddleCenter };
        }

        void OnGUI()
        {
            InitStyles();
            scale = Screen.height / H;
            W = Screen.width / scale;
            GUI.matrix = Matrix4x4.TRS(Vector3.zero, Quaternion.identity, new Vector3(scale, scale, 1f));

            switch (gm.State)
            {
                case GameState.Title: DrawTitle(); break;
                case GameState.Briefing: DrawBriefing(); break;
                case GameState.Mission: DrawHud(); break;
                case GameState.Surgery: DrawSurgery(); break;
                case GameState.Ending: DrawEnding(); break;
            }
        }

        // ---------------------------------------------------------------- helpers

        float SafeLeft => Mathf.Max(60f, Screen.safeArea.xMin / scale + 20f);
        float SafeRight => W - Mathf.Max(60f, (Screen.width - Screen.safeArea.xMax) / scale + 20f);

        static void Fill(Rect r, Color c)
        {
            var old = GUI.color;
            GUI.color = c;
            GUI.DrawTexture(r, Prims.White);
            GUI.color = old;
        }

        static void Label(Rect r, string text, GUIStyle style, Color color)
        {
            style.normal.textColor = color;
            GUI.Label(r, text, style);
        }

        bool Button(Rect r, string text, Color? tint = null)
        {
            var c = tint ?? Accent;
            Fill(r, new Color(c.r, c.g, c.b, 0.85f));
            Fill(new Rect(r.x, r.yMax - 5f, r.width, 5f), new Color(0f, 0f, 0f, 0.4f));
            Label(r, text, buttonStyle, Bone);
            return GUI.Button(r, GUIContent.none, GUIStyle.none);
        }

        void Bar(Rect r, float fraction, Color color)
        {
            Fill(r, new Color(0f, 0f, 0f, 0.6f));
            Fill(new Rect(r.x + 3f, r.y + 3f, (r.width - 6f) * Mathf.Clamp01(fraction), r.height - 6f), color);
        }

        static void Circle(Vector2 center, float radius, Texture2D tex, Color color)
        {
            var old = GUI.color;
            GUI.color = color;
            GUI.DrawTexture(new Rect(center.x - radius, center.y - radius, radius * 2f, radius * 2f), tex);
            GUI.color = old;
        }

        /// <summary>Screen pixels (bottom-left origin) to virtual GUI units (top-left origin).</summary>
        Vector2 ToGui(Vector2 screen) => new Vector2(screen.x / scale, (Screen.height - screen.y) / scale);

        Color HumanityColor(float h) => Color.Lerp(new Color(0.75f, 0.1f, 0.1f), new Color(0.4f, 0.85f, 0.95f), h / 100f);

        // ---------------------------------------------------------------- screens

        void DrawTitle()
        {
            Fill(new Rect(0, 0, W, H), new Color(0.03f, 0.03f, 0.04f));
            float pulse = 0.75f + Mathf.Sin(Time.unscaledTime * 1.3f) * 0.08f;
            Fill(new Rect(0, 430, W, 4), new Color(Accent.r, Accent.g, Accent.b, pulse));
            Label(new Rect(0, 230, W, 180), "IRON REQUIEM", titleStyle, Bone);
            Label(new Rect(0, 450, W, 60), "Every time you come home, there is less of you to bring.", centerStyle, Dim);

            float bw = 520f, x = (W - bw) * 0.5f;
            if (Button(new Rect(x, 600, bw, 100), "NEW CAMPAIGN")) gm.NewGame();
            if (PilotState.HasSave)
            {
                if (Button(new Rect(x, 730, bw, 100), "CONTINUE", new Color(0.3f, 0.32f, 0.36f))) gm.ContinueGame();
                var p = gm.Pilot;
                Label(new Rect(0, 845, W, 40), $"Mission {p.MissionIndex + 1}   ·   Humanity {p.Humanity:0}%", centerStyle, Dim);
            }
            Label(new Rect(0, H - 70, W, 40), "Prototype build", centerStyle, new Color(0.4f, 0.4f, 0.42f));
        }

        void DrawBriefing()
        {
            var p = gm.Pilot;
            var m = gm.CurrentMission;
            Fill(new Rect(0, 0, W, H), new Color(0.05f, 0.05f, 0.06f));
            float left = SafeLeft, right = SafeRight;
            float colW = (right - left) * 0.56f;

            Label(new Rect(left, 60, colW, 40), m.IsFinal ? "FINAL OPERATION" : $"MISSION {p.MissionIndex + 1} / {MissionDatabase.All.Length - 1}", smallStyle, Accent);
            Label(new Rect(left, 100, colW, 80), m.Codename, headerStyle, Bone);
            Label(new Rect(left, 180, colW, 40), m.Location.ToUpperInvariant(), smallStyle, Dim);
            Label(new Rect(left, 250, colW, 380), m.Briefing, bodyStyle, Bone);
            string obj = m.IsFinal ? "OBJECTIVE: Destroy 3 shield pylons. Reach the core." : $"OBJECTIVE: Destroy {m.KillTarget} hostiles. Reach extraction.";
            Label(new Rect(left, 640, colW, 50), obj, bodyStyle, Accent);

            float px = left + colW + 60f, pw = right - px;
            Fill(new Rect(px - 30, 50, pw + 30, 820), Panel);
            Label(new Rect(px, 70, pw, 60), "PILOT", headerStyle, Bone);
            Label(new Rect(px, 150, pw, 40), $"CONDITION: {p.TierName}   {p.Humanity:0}%", bodyStyle, HumanityColor(p.Humanity));
            Bar(new Rect(px, 200, pw - 20, 22), p.Humanity / 100f, HumanityColor(p.Humanity));
            Label(new Rect(px, 240, pw - 20, 120), Narrative.MedicalNote(p.Tier), smallStyle, Dim);

            var s = p.Stats;
            Label(new Rect(px, 360, pw, 200),
                $"ARMOR {s.MaxArmor:0}\nSPEED {s.Speed:0.0}\nDAMAGE {s.Damage:0.0}\nFIRE RATE {s.FireRate:0.0}/s\nBOOST {s.BoostFuel:0}",
                smallStyle, Bone);

            string implants = p.Implants.Count == 0 ? "None. Still all flesh." : "";
            int from = Mathf.Max(0, p.Implants.Count - 6);
            for (int i = from; i < p.Implants.Count; i++)
            {
                var imp = ImplantDatabase.Get(p.Implants[i]);
                if (imp != null) implants += "· " + imp.Name + "\n";
            }
            Label(new Rect(px, 570, pw, 40), $"IMPLANTS ({p.Implants.Count})", smallStyle, Accent);
            Label(new Rect(px, 610, pw - 20, 250), implants, smallStyle, Bone);

            if (Button(new Rect(right - 420, H - 160, 420, 110), m.IsFinal ? "BEGIN REQUIEM" : "LAUNCH")) gm.Launch();
            if (Button(new Rect(left, H - 140, 260, 80), "TITLE", new Color(0.25f, 0.25f, 0.28f))) gm.ReturnToTitle();
        }

        void DrawSurgery()
        {
            var p = gm.Pilot;
            Fill(new Rect(0, 0, W, H), new Color(0.06f, 0.07f, 0.07f));
            float left = SafeLeft, right = SafeRight, width = right - left;

            Label(new Rect(left, 50, width, 80), "MAINTENANCE BAY", headerStyle, Bone);
            string status = gm.LastMissionFailed
                ? "Chassis destroyed. Pilot recovered from the wreckage. Mission will be repeated."
                : $"Mission complete. Damage sustained: {gm.LastDamageFraction * 100f:0}%.";
            Label(new Rect(left, 130, width, 40), status, bodyStyle, Dim);

            Label(new Rect(right - 520, 60, 520, 40), $"HUMANITY {p.Humanity:0}%", bodyStyle, HumanityColor(p.Humanity));
            Bar(new Rect(right - 520, 105, 520, 20), p.Humanity / 100f, HumanityColor(p.Humanity));

            if (gm.PendingPatches > 0)
            {
                var organ = p.CurrentOrgan;
                string partName = organ != null ? organ.Name : "EVERYTHING";
                string injury = organ != null ? organ.Injury : "Further damage to existing implants.";
                Label(new Rect(left, 210, width, 40), $"PATCHES REQUIRED: {gm.PendingPatches}", smallStyle, Accent);
                Label(new Rect(left, 250, width, 70), $"DAMAGED: {partName}", headerStyle, Bone);
                Label(new Rect(left, 330, width, 50), injury, bodyStyle, Dim);
                Label(new Rect(left, 380, width, 40), "Replacement is mandatory. Select the implant.", smallStyle, Dim);

                var options = organ != null ? organ.Options : new[] { ImplantDatabase.Redundancy };
                float gap = 40f;
                float cw = (width - gap * (options.Length - 1)) / options.Length;
                for (int i = 0; i < options.Length; i++)
                {
                    var imp = options[i];
                    var r = new Rect(left + i * (cw + gap), 450, cw, 430);
                    Fill(r, new Color(0.12f, 0.13f, 0.14f, 0.95f));
                    Fill(new Rect(r.x, r.y, r.width, 6), Accent);
                    Label(new Rect(r.x + 30, r.y + 30, r.width - 60, 60), imp.Name.ToUpperInvariant(), headerStyle, Bone);
                    Label(new Rect(r.x + 30, r.y + 110, r.width - 60, 120), imp.Description, bodyStyle, Dim);
                    Label(new Rect(r.x + 30, r.y + 240, r.width - 60, 80), imp.StatLine(), bodyStyle, new Color(0.6f, 0.9f, 1f));
                    Label(new Rect(r.x + 30, r.y + 330, r.width - 60, 50), $"-{imp.HumanityCost:0} HUMANITY", bodyStyle, Accent);
                    if (GUI.Button(r, GUIContent.none, GUIStyle.none)) gm.ChooseImplant(imp);
                }
            }
            else
            {
                Label(new Rect(left, 260, width * 0.8f, 160), gm.LastLog ?? "", logStyle, Bone);
                if (gm.MachineTakeover)
                    Label(new Rect(left, 440, width * 0.8f, 100), Narrative.MachineTakeover, bodyStyle, Accent);
                if (Button(new Rect(right - 520, H - 170, 520, 110), "RETURN TO HANGAR")) gm.LeaveSurgery();
            }
        }

        void DrawHud()
        {
            var m = gm.Mission;
            if (m == null || m.Player == null) return;
            var player = m.Player;
            var p = gm.Pilot;
            float left = SafeLeft, right = SafeRight;

            // Top-left: armor and boost fuel.
            Label(new Rect(left, 24, 400, 34), "ARMOR", smallStyle, Bone);
            Bar(new Rect(left + 110, 28, 380, 26), player.Armor / Mathf.Max(1f, player.MaxArmor),
                Color.Lerp(new Color(0.9f, 0.15f, 0.1f), new Color(0.85f, 0.85f, 0.8f), player.Armor / Mathf.Max(1f, player.MaxArmor)));
            Label(new Rect(left, 64, 400, 34), "BOOST", smallStyle, Bone);
            Bar(new Rect(left + 110, 68, 380, 18), player.Fuel / Mathf.Max(1f, player.MaxFuel), new Color(1f, 0.6f, 0.2f));

            // Top-centre: objective. Top-right: what is left of the pilot.
            Label(new Rect(0, 24, W, 44), m.Objective, new GUIStyle(centerStyle) { fontStyle = FontStyle.Bold }, Bone);
            var hs = new GUIStyle(smallStyle) { alignment = TextAnchor.UpperRight };
            Label(new Rect(right - 500, 24, 500, 34), $"HUMANITY {p.Humanity:0}%", hs, HumanityColor(p.Humanity));
            Label(new Rect(right - 500, 60, 500, 34), Narrative.HeartRate(p), hs, Dim);

            // Crosshair.
            var c = new Vector2(W * 0.5f, H * 0.5f);
            Circle(c, 18f, Prims.Ring, new Color(1f, 1f, 1f, 0.8f));
            Circle(c, 3f, Prims.Disc, Color.white);

            DrawObjectiveMarker(m);
            if (MechInput.TouchMode && !m.Ended) DrawTouchControls();

            if (m.Dropping)
                Label(new Rect(0, H * 0.3f, W, 60), "CARRIER DROP. BRACE FOR IMPACT.", new GUIStyle(centerStyle) { fontSize = 44, fontStyle = FontStyle.Bold }, Accent);

            if (m.Ended && !m.Succeeded)
            {
                Fill(new Rect(0, 0, W, H), new Color(0f, 0f, 0f, 0.5f));
                Label(new Rect(0, H * 0.4f, W, 100), "SIGNAL LOST", titleStyle, Accent);
                Label(new Rect(0, H * 0.4f + 120, W, 50), "Recovery team dispatched. The surgeons are waiting.", centerStyle, Dim);
            }
            else if (m.Ended && !m.Def.IsFinal)
            {
                Label(new Rect(0, H * 0.4f, W, 100), "EXTRACTED", titleStyle, Bone);
            }

            if (m.DetonationProgress > 0f)
                Fill(new Rect(0, 0, W, H), new Color(1f, 0.97f, 0.9f, m.DetonationProgress * m.DetonationProgress));
        }

        void DrawObjectiveMarker(MissionController m)
        {
            var marker = m.ObjectiveMarker;
            var cam = gm.Atmos.Cam;
            if (!marker.HasValue || cam == null) return;
            var sp = cam.WorldToScreenPoint(marker.Value);
            float dist = Vector3.Distance(m.Player.transform.position, marker.Value);
            if (sp.z < 0f) { sp.x = Screen.width - sp.x; sp.y = 0f; }
            var g = ToGui(sp);
            g.x = Mathf.Clamp(g.x, 80f, W - 80f);
            g.y = Mathf.Clamp(g.y, 120f, H - 80f);
            var color = m.Def.IsFinal ? Accent : new Color(0.4f, 1f, 0.55f);
            Circle(g, 14f, Prims.Disc, color);
            Label(new Rect(g.x - 150f, g.y + 18f, 300f, 40f), $"{dist:0} m", centerStyle, color);
        }

        void DrawTouchControls()
        {
            var stick = MechInput.MoveStick;
            float r = MechInput.StickRadius / scale;
            if (stick.Finger >= 0)
            {
                Circle(ToGui(stick.Origin), r, Prims.Ring, new Color(1f, 1f, 1f, 0.5f));
                Circle(ToGui(stick.Current), r * 0.45f, Prims.Disc, new Color(1f, 1f, 1f, 0.45f));
            }
            else
            {
                var hint = new Vector2(SafeLeft + r + 40f, H - r - 80f);
                Circle(hint, r, Prims.Ring, new Color(1f, 1f, 1f, 0.18f));
                Label(new Rect(hint.x - 100f, hint.y - 20f, 200f, 40f), "MOVE", centerStyle, new Color(1f, 1f, 1f, 0.3f));
            }

            var fc = ToGui(MechInput.FireCenter);
            float fr = MechInput.FireRadius / scale;
            Circle(fc, fr, Prims.Disc, new Color(Accent.r, Accent.g, Accent.b, MechInput.FireHeld ? 0.75f : 0.4f));
            Label(new Rect(fc.x - fr, fc.y - 20f, fr * 2f, 40f), "FIRE", buttonStyle, Bone);

            var bc = ToGui(MechInput.BoostCenter);
            float br = MechInput.BoostRadius / scale;
            Circle(bc, br, Prims.Disc, new Color(1f, 0.6f, 0.2f, MechInput.BoostHeld ? 0.75f : 0.35f));
            Label(new Rect(bc.x - br, bc.y - 20f, br * 2f, 40f), "BOOST", new GUIStyle(buttonStyle) { fontSize = 28 }, Bone);

            var mc = ToGui(MechInput.ModeCenter);
            float mr = MechInput.ModeRadius / scale;
            var player = gm.Mission != null ? gm.Mission.Player : null;
            bool walking = player != null && player.Walking;
            Circle(mc, mr, Prims.Disc, new Color(0.55f, 0.6f, 0.45f, MechInput.ModeHeld ? 0.75f : 0.35f));
            Label(new Rect(mc.x - mr, mc.y - 20f, mr * 2f, 40f), walking ? "WHEELS" : "WALK", new GUIStyle(buttonStyle) { fontSize = 24 }, Bone);
        }

        void DrawEnding()
        {
            float t = gm.StateTime;
            Fill(new Rect(0, 0, W, H), Color.black);
            if (t < 2f) Fill(new Rect(0, 0, W, H), new Color(1f, 0.97f, 0.9f, 1f - t / 2f));

            var lines = Narrative.Ending(gm.Pilot);
            float y = 220f;
            for (int i = 0; i < lines.Length; i++)
            {
                float appear = 2.2f + i * 2.8f;
                float a = Mathf.Clamp01((t - appear) / 1.2f);
                if (a <= 0f) break;
                Label(new Rect(0, y, W, 60), lines[i], centerStyle, new Color(Bone.r, Bone.g, Bone.b, a));
                y += 80f;
            }

            float endT = 2.2f + lines.Length * 2.8f + 1f;
            if (t > endT)
            {
                float a = Mathf.Clamp01((t - endT) / 2f);
                Label(new Rect(0, H - 330, W, 160), "IRON REQUIEM", titleStyle, new Color(Accent.r, Accent.g, Accent.b, a));
                if (t > endT + 2f && Button(new Rect((W - 460) * 0.5f, H - 150, 460, 100), "RETURN TO TITLE", new Color(0.25f, 0.25f, 0.28f)))
                    gm.ReturnToTitle();
            }
        }
    }
}
