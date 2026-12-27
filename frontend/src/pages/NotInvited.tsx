import { Link } from "react-router-dom";

import styles from "./NotInvited.module.css";

export function NotInvited() {
  return (
    <main>
      <h1>You're not on the invite list</h1>
      <p>
        Momentum is invite-only for now, and that Google account isn't on the list. Ask the person
        who invited you to add it.
      </p>
      <Link className={styles.back} to="/sign-in">
        Back to sign in
      </Link>
    </main>
  );
}
