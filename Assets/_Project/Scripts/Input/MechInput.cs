using System.Collections.Generic;
using UnityEngine;
#if ENABLE_INPUT_SYSTEM
using UnityEngine.InputSystem;
#endif

namespace IronRequiem
{
    /// <summary>
    /// One place for all controls.
    /// Touch: left side = floating move stick, right side = drag to look, FIRE, BOOST and MODE buttons.
    /// Keyboard/mouse (editor): WASD move, hold right mouse to look, left mouse fire, Space boost, Q change mode.
    /// Gamepad: left stick move, right stick look, right trigger fire, south button boost, north button change mode.
    /// Works with either the new Input System or the legacy Input Manager.
    /// </summary>
    public static class MechInput
    {
        public class Stick
        {
            public int Finger = -1;
            public Vector2 Origin, Current, Value;
        }

        struct TouchPoint
        {
            public int Id;
            public Vector2 Pos;
            public bool Began, Ended;
        }

        public static readonly Stick MoveStick = new Stick();
        public static Vector2 Move { get; private set; }
        public static Vector2 LookDegrees { get; private set; }
        public static bool Fire { get; private set; }
        public static bool Boost { get; private set; }
        /// <summary>Held to change between wheel and walking mode (the mech acts on the press).</summary>
        public static bool ChangeMode { get; private set; }
        public static bool TouchMode { get; private set; }
        public static bool FireHeld => fireFinger >= 0;
        public static bool BoostHeld => boostFinger >= 0;
        public static bool ModeHeld => modeFinger >= 0;

        static int lookFinger = -1, fireFinger = -1, boostFinger = -1, modeFinger = -1;
        static Vector2 lookLast;
        static int polledFrame = -1;
        static readonly List<TouchPoint> touches = new List<TouchPoint>();

        // Layout in screen pixels (origin bottom-left), scaled by screen height.
        public static float StickRadius => Screen.height * 0.11f;
        public static Vector2 FireCenter => new Vector2(Screen.width - Screen.height * 0.2f, Screen.height * 0.24f);
        public static float FireRadius => Screen.height * 0.12f;
        public static Vector2 BoostCenter => new Vector2(Screen.width - Screen.height * 0.45f, Screen.height * 0.13f);
        public static float BoostRadius => Screen.height * 0.085f;
        public static Vector2 ModeCenter => new Vector2(Screen.width - Screen.height * 0.17f, Screen.height * 0.5f);
        public static float ModeRadius => Screen.height * 0.075f;

        // Play mode starts without a domain reload, so clear input state from the last run.
        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.SubsystemRegistration)]
        static void ResetStatics()
        {
            Reset();
            polledFrame = -1;
            TouchMode = false;
            touches.Clear();
        }

        public static void Reset()
        {
            MoveStick.Finger = lookFinger = fireFinger = boostFinger = modeFinger = -1;
            MoveStick.Value = Vector2.zero;
            Move = LookDegrees = Vector2.zero;
            Fire = Boost = ChangeMode = false;
        }

        public static void Poll()
        {
            if (polledFrame == Time.frameCount) return;
            polledFrame = Time.frameCount;

            Vector2 move = Vector2.zero, look = Vector2.zero;
            bool fire = false, boost = false, mode = false;

            ReadTouches();
            if (touches.Count > 0 || Application.isMobilePlatform) TouchMode = true;
            ProcessTouches(ref look);
            move += MoveStick.Value;
            fire |= fireFinger >= 0;
            boost |= boostFinger >= 0;
            mode |= modeFinger >= 0;

            ReadKeyboardMouse(ref move, ref look, ref fire, ref boost, ref mode);
            ReadGamepad(ref move, ref look, ref fire, ref boost, ref mode);

            Move = Vector2.ClampMagnitude(move, 1f);
            LookDegrees = look;
            Fire = fire;
            Boost = boost;
            ChangeMode = mode;
        }

        static void ProcessTouches(ref Vector2 look)
        {
            float w = Screen.width;
            foreach (var t in touches)
            {
                if (!t.Began) continue;
                if (boostFinger < 0 && Vector2.Distance(t.Pos, BoostCenter) < BoostRadius * 1.15f)
                {
                    boostFinger = t.Id;
                }
                else if (modeFinger < 0 && Vector2.Distance(t.Pos, ModeCenter) < ModeRadius * 1.15f)
                {
                    modeFinger = t.Id;
                }
                else if (fireFinger < 0 && Vector2.Distance(t.Pos, FireCenter) < FireRadius * 1.15f)
                {
                    fireFinger = t.Id;
                    if (lookFinger < 0) { lookFinger = t.Id; lookLast = t.Pos; }
                }
                else if (MoveStick.Finger < 0 && t.Pos.x < w * 0.45f)
                {
                    MoveStick.Finger = t.Id;
                    MoveStick.Origin = MoveStick.Current = t.Pos;
                }
                else if (lookFinger < 0 && t.Pos.x >= w * 0.45f)
                {
                    lookFinger = t.Id;
                    lookLast = t.Pos;
                }
            }

            // Move stick (floating: the base follows the thumb if it drags too far).
            if (Find(MoveStick.Finger, out var mt))
            {
                MoveStick.Current = mt.Pos;
                var delta = MoveStick.Current - MoveStick.Origin;
                float r = StickRadius;
                if (delta.magnitude > r) MoveStick.Origin = MoveStick.Current - delta.normalized * r;
                MoveStick.Value = (MoveStick.Current - MoveStick.Origin) / r;
            }
            else
            {
                MoveStick.Finger = -1;
                MoveStick.Value = Vector2.zero;
            }

            if (Find(lookFinger, out var lt))
            {
                var delta = lt.Pos - lookLast;
                lookLast = lt.Pos;
                look += delta * (110f / Screen.height);
            }
            else lookFinger = -1;

            if (!Find(fireFinger, out _)) fireFinger = -1;
            if (!Find(boostFinger, out _)) boostFinger = -1;
            if (!Find(modeFinger, out _)) modeFinger = -1;
        }

        static bool Find(int id, out TouchPoint tp)
        {
            tp = default;
            if (id < 0) return false;
            foreach (var t in touches)
            {
                if (t.Id != id) continue;
                tp = t;
                return !t.Ended;
            }
            return false;
        }

#if ENABLE_INPUT_SYSTEM
        static void ReadTouches()
        {
            touches.Clear();
            var ts = Touchscreen.current;
            if (ts == null) return;
            foreach (var t in ts.touches)
            {
                bool pressed = t.press.isPressed;
                bool began = t.press.wasPressedThisFrame;
                bool ended = t.press.wasReleasedThisFrame;
                if (!pressed && !ended) continue;
                touches.Add(new TouchPoint { Id = t.touchId.ReadValue(), Pos = t.position.ReadValue(), Began = began, Ended = ended || !pressed });
            }
        }

        static void ReadKeyboardMouse(ref Vector2 move, ref Vector2 look, ref bool fire, ref bool boost, ref bool mode)
        {
            if (Application.isMobilePlatform) return;
            var kb = Keyboard.current;
            if (kb != null)
            {
                if (kb.wKey.isPressed) move.y += 1;
                if (kb.sKey.isPressed) move.y -= 1;
                if (kb.dKey.isPressed) move.x += 1;
                if (kb.aKey.isPressed) move.x -= 1;
                boost |= kb.spaceKey.isPressed;
                mode |= kb.qKey.isPressed;
            }
            var mouse = Mouse.current;
            if (mouse != null)
            {
                fire |= mouse.leftButton.isPressed;
                if (mouse.rightButton.isPressed) look += mouse.delta.ReadValue() * 0.15f;
            }
        }

        static void ReadGamepad(ref Vector2 move, ref Vector2 look, ref bool fire, ref bool boost, ref bool mode)
        {
            var pad = Gamepad.current;
            if (pad == null) return;
            move += pad.leftStick.ReadValue();
            look += pad.rightStick.ReadValue() * 160f * Time.deltaTime;
            fire |= pad.rightTrigger.isPressed;
            boost |= pad.buttonSouth.isPressed || pad.leftTrigger.isPressed;
            mode |= pad.buttonNorth.isPressed;
        }
#else
        static Vector2 lastMouse;

        static void ReadTouches()
        {
            touches.Clear();
            for (int i = 0; i < Input.touchCount; i++)
            {
                var t = Input.GetTouch(i);
                touches.Add(new TouchPoint
                {
                    Id = t.fingerId, Pos = t.position, Began = t.phase == TouchPhase.Began,
                    Ended = t.phase == TouchPhase.Ended || t.phase == TouchPhase.Canceled
                });
            }
        }

        static void ReadKeyboardMouse(ref Vector2 move, ref Vector2 look, ref bool fire, ref bool boost, ref bool mode)
        {
            if (Application.isMobilePlatform) return;
            if (Input.GetKey(KeyCode.W)) move.y += 1;
            if (Input.GetKey(KeyCode.S)) move.y -= 1;
            if (Input.GetKey(KeyCode.D)) move.x += 1;
            if (Input.GetKey(KeyCode.A)) move.x -= 1;
            boost |= Input.GetKey(KeyCode.Space);
            mode |= Input.GetKey(KeyCode.Q);
            fire |= Input.GetMouseButton(0);
            Vector2 mp = Input.mousePosition;
            if (Input.GetMouseButton(1) && !Input.GetMouseButtonDown(1)) look += (mp - lastMouse) * 0.15f;
            lastMouse = mp;
        }

        static void ReadGamepad(ref Vector2 move, ref Vector2 look, ref bool fire, ref bool boost, ref bool mode)
        {
            // Legacy Input Manager: keyboard covers editor testing; use the Input System for gamepads.
        }
#endif
    }
}
