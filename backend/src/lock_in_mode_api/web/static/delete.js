// "Delete my account" for someone who signed in with Google and no longer has the app
// (ADR 0052). No Google script is loaded on our page: the browser goes to Google, picks the
// account and comes back with an ID token after the # (which is never sent to a server by
// itself). The token is tied to this visit by a nonce, and nothing is deleted until the
// person says yes here.
(() => {
  'use strict';
  const NONCE = 'lockin.delete-nonce';
  const $ = (id) => document.getElementById(id);
  const show = (id, on) => { $(id).hidden = !on; };
  const say = (id, words) => { $(id).textContent = words; show(id, true); };
  const OFF = 'Deleting with Google isn’t available here right now. Use the app or email below.';

  const back = new URLSearchParams(location.hash.slice(1));
  // Off the address bar and out of the history at once: a token is a key.
  if (location.hash) history.replaceState(null, '', location.pathname);
  let nonce = null;
  try {
    nonce = sessionStorage.getItem(NONCE);
    sessionStorage.removeItem(NONCE);
  } catch { /* storage blocked: they start again */ }
  const token = back.get('id_token');

  async function sha256(text) {
    const bytes = await crypto.subtle.digest('SHA-256', new TextEncoder().encode(text));
    return [...new Uint8Array(bytes)].map((b) => b.toString(16).padStart(2, '0')).join('');
  }

  async function offerGoogle() {
    try {
      const answer = await fetch('/api/v1/auth/providers');
      const id = answer.ok ? (await answer.json()).google_client_id : null;
      if (!id) return say('google-line', OFF);
      $('ask-google').onclick = async () => {
        try {
          const raw = [...crypto.getRandomValues(new Uint8Array(32))]
            .map((b) => b.toString(16).padStart(2, '0')).join('');
          sessionStorage.setItem(NONCE, raw);
          const to = new URL('https://accounts.google.com/o/oauth2/v2/auth');
          to.search = new URLSearchParams({
            client_id: id,
            redirect_uri: location.origin + '/delete-account',
            response_type: 'id_token',
            scope: 'openid',
            nonce: await sha256(raw),
            prompt: 'select_account',
          });
          location.assign(to);
        } catch {
          say('problem', 'This browser blocked it. Try another browser, or email us.');
        }
      };
      show('ask-google', true);
    } catch {
      say('google-line', OFF);
    }
  }

  async function remove() {
    $('yes').disabled = true;
    show('problem', false);
    try {
      const answer = await fetch('/api/v1/auth/google/delete-account', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ id_token: token, nonce }),
      });
      const body = await answer.json().catch(() => ({}));
      if (answer.status === 202) {
        const day = new Date(body.delete_after)
          .toLocaleDateString('en-GB', { day: 'numeric', month: 'long', year: 'numeric' });
        show('google-line', false);
        show('confirm', false);
        return say('done', `Done. Your account is closed and will be erased on ${day}. Changed your mind? Sign in to the app before then.`);
      }
      if (body.code === 'account_not_found') {
        show('confirm', false);
        say('problem', 'That Google account has no Lock In Mode account. Maybe you used another one, or trained as a guest.');
        return offerGoogle();
      }
      if (body.code === 'invalid_id_token') {
        show('confirm', false);
        say('problem', 'That took too long. Continue with Google again.');
        return offerGoogle();
      }
      say('problem', 'That didn’t work. Your account is unchanged. Try again in a minute.');
    } catch {
      say('problem', 'No connection. Your account is unchanged. Try again.');
    }
    $('yes').disabled = false;
  }

  if (token && nonce) {
    show('confirm', true);
    $('yes').onclick = remove;
    $('no').onclick = () => {
      show('confirm', false);
      say('done', 'Nothing was deleted. Your account is as it was.');
    };
  } else {
    if (back.get('error') || token) say('problem', 'Google didn’t confirm it. Nothing was deleted. Try again.');
    void offerGoogle();
  }
})();
