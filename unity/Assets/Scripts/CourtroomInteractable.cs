using System;
using UnityEngine;
using UnityEngine.EventSystems;

namespace NizamEQanoon.Unity
{
    public interface IInteractable
    {
        string InteractionId { get; }
        void Interact();
    }

    // Reusable physical interaction bridge; the callback submits a backend-owned action.
    public sealed class CourtroomInteractable : MonoBehaviour, IInteractable
    {
        private Action onInteract;
        private Renderer targetRenderer;
        private Color originalColor;
        public string InteractionId { get; private set; }

        public void Initialize(string id, Action callback)
        {
            InteractionId = id; onInteract = callback; targetRenderer = GetComponent<Renderer>();
            if (targetRenderer != null) originalColor = targetRenderer.material.color;
        }

        public void Interact() { onInteract?.Invoke(); }
        private void OnMouseDown() { if (EventSystem.current == null || !EventSystem.current.IsPointerOverGameObject()) Interact(); }
        private void OnMouseEnter() { if (targetRenderer != null) targetRenderer.material.color = Color.Lerp(originalColor, Color.white, .08f); }
        private void OnMouseExit() { if (targetRenderer != null) targetRenderer.material.color = originalColor; }
    }
}
