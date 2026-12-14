using UnityEngine;

namespace IronRequiem
{
    /// <summary>
    /// Second-order spring dynamics: follows a target with a natural frequency, damping and
    /// response. Low damping overshoots and settles like a servo; response below zero
    /// anticipates (winds back before moving).
    /// </summary>
    public class SecondOrder
    {
        public float Value, Velocity;
        float prevInput, k1, k2, k3;

        /// <param name="frequency">How fast it responds, in Hz.</param>
        /// <param name="damping">1 = no overshoot, below 1 = overshoot and settle.</param>
        /// <param name="response">0 = eases in, above 1 = overshoots, below 0 = anticipates.</param>
        public SecondOrder(float frequency, float damping, float response, float initial)
        {
            SetParams(frequency, damping, response);
            Value = prevInput = initial;
        }

        public void SetParams(float frequency, float damping, float response)
        {
            float w = 2f * Mathf.PI * Mathf.Max(0.01f, frequency);
            k1 = damping / (Mathf.PI * Mathf.Max(0.01f, frequency));
            k2 = 1f / (w * w);
            k3 = response * damping / w;
        }

        public void Reset(float value)
        {
            Value = prevInput = value;
            Velocity = 0f;
        }

        public float Update(float dt, float input)
        {
            if (dt <= 0f) return Value;
            float inputVel = (input - prevInput) / dt;
            prevInput = input;
            // Clamp k2 so the integration stays stable on long frames.
            float k2s = Mathf.Max(k2, Mathf.Max(dt * dt / 2f + dt * k1 / 2f, dt * k1));
            Value += dt * Velocity;
            Velocity += dt * (input + k3 * inputVel - Value - k1 * Velocity) / k2s;
            return Value;
        }
    }

    /// <summary>Three independent <see cref="SecondOrder"/> springs, one per axis.</summary>
    public class SecondOrder3
    {
        readonly SecondOrder x, y, z;

        public SecondOrder3(float frequency, float damping, float response, Vector3 initial)
        {
            x = new SecondOrder(frequency, damping, response, initial.x);
            y = new SecondOrder(frequency, damping, response, initial.y);
            z = new SecondOrder(frequency, damping, response, initial.z);
        }

        public Vector3 Value => new Vector3(x.Value, y.Value, z.Value);

        public void SetParams(float frequency, float damping, float response)
        {
            x.SetParams(frequency, damping, response);
            y.SetParams(frequency, damping, response);
            z.SetParams(frequency, damping, response);
        }

        public void AddVelocity(Vector3 v)
        {
            x.Velocity += v.x;
            y.Velocity += v.y;
            z.Velocity += v.z;
        }

        public void Reset(Vector3 v)
        {
            x.Reset(v.x);
            y.Reset(v.y);
            z.Reset(v.z);
        }

        public Vector3 Update(float dt, Vector3 input) =>
            new Vector3(x.Update(dt, input.x), y.Update(dt, input.y), z.Update(dt, input.z));
    }
}
