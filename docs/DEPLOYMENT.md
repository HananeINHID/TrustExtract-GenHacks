# Deployment

Firebase Hosting serves the built static HTMX frontend assets at
[trustextract.web.app](https://trustextract.web.app). The Python Local AI
Companion serves the Jinja application and local document workflow. The hosted
page uses its small TypeScript Firebase AI Logic adapter for approved cloud
inference. See [firebase.json](../firebase.json) and the companion deployment
requirements below.

## Hosting release

From the repository root, a maintainer with access to the `trustextract` Firebase project can build and deploy the Hosting target. Configure production Web SDK values and the reCAPTCHA Enterprise site key before building. Keep the App Check debug flag disabled. See [Firebase setup](FIREBASE_SETUP.md).

```sh
npm --prefix frontend ci
npm --prefix frontend run build
firebase deploy --only hosting --project trustextract
```

These commands require the Firebase CLI and an authorized Firebase login. The Hosting target serves static assets. The Python companion and model run on the user’s device. The [academic extraction API](../cloud-ai/README.md) is a separate evaluation service.
