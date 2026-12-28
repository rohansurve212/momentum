import forms from "../styles/forms.module.css";

/** Point the field's `aria-describedby` at `id` while there is a message. */
export function FieldError({ id, message }: { id: string; message?: string }) {
  if (!message) return null;
  return (
    <p id={id} className={forms.error}>
      {message}
    </p>
  );
}
