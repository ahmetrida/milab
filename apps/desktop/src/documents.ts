import { notices as modelNotices } from './modelTerms'
import project from '../../../LICENSE?raw'
import windowsTerms from '../windows/notices/python-windows-conditions.txt?raw'
import sans from '../assets/GoogleSansFlex-OFL.txt?raw'
import code from '../assets/GoogleSansCode-OFL.txt?raw'
import lucide from '../assets/Lucide-LICENSE.txt?raw'
import svelte from '../assets/Svelte-LICENSE.txt?raw'

export const documents: Record<string, { title: string; sections: string[][]; notices?: string[][] }> = {
  terms: {
    title: 'General Terms and Conditions',
    sections: [
      [
        'Using Meridian',
        'Ahmet Rida maintains Meridian Inference Lab at github.com/ahmetrida/milab. Local AI requires no Meridian account or subscription. The MIT licence covers the project, including its warranty disclaimer. These usage notes do not limit your MIT rights.'
      ],
      [
        'Separate software',
        'Ollama, downloaded models and operating system components have their own terms. Check the exact model and publisher before downloading or using a variant. You are responsible for permissions, data costs and device resources.'
      ],
      [
        'Windows components',
        'The Windows packages include Python libraries with Microsoft Distributable Code. Use and redistribute that code only under the additional conditions below. They apply to the Microsoft components alone. Preserve the licence notices when sharing a copy.'
      ],
      [
        'Your choices',
        'You can read documents and review saved results without connecting. Meridian remembers this revision locally after a successful connection. Connecting does not authorise a model download, a benchmark or a software update.'
      ]
    ],
    notices: [['Python for Windows · Additional conditions', windowsTerms]]
  },
  usage: {
    title: 'Usage Conditions',
    sections: [
      [
        'Before running a model',
        'Use only models and inputs you have permission to process. Review the licence and acceptable-use policy for the exact variant and your intended use. Follow local law and your organisation’s rules. A model download can incur data charges.'
      ],
      [
        'Protect sensitive information',
        'Ollama is separate software. Check its cloud settings and logs before testing. Avoid private prompts or credentials. Verify that a report is safe to share with its intended readers.'
      ],
      [
        'Check the response',
        'Outputs can contain mistakes, harmful content or unsafe instructions. Verify advice independently. Never run an unfamiliar command just because a model suggested it.'
      ],
      [
        'Respect the device',
        'Large models and long tests can consume memory, storage, power and cooling capacity. Save other work and stop if the device becomes unstable. Stopping a benchmark keeps committed trials. Ollama may finish a request after Meridian stops waiting.'
      ]
    ]
  },
  privacy: {
    title: 'Privacy Policy',
    sections: [
      [
        'Scope',
        'This notice describes the native desktop app. The command line and browser workspace have separate report options, including private output. See the project security guide before using those options.'
      ],
      [
        'What stays here',
        'The desktop webview stores preferences, the agreement version, the default model if chosen and lesson progress locally. Local benchmark history uses the existing LocalInferenceLab SQLite database. Stored fields include timestamps, model names, identifiers, device details, settings, prompt fingerprints, counters and trial outcomes. With recording enabled, measured requests can include system CPU and RAM observations and a final Ollama snapshot. Transfer status is stored separately. Run titles and saved comparison names, ordered references and method versions are stored beside history when you first use them.'
      ],
      [
        'Prompts and answers',
        'Custom drafts stay in memory while editing. Tests send prompts to local Ollama. Meridian does not write custom prompt text, answers or thinking text into native benchmark history. The runtime has its own privacy settings. Desktop reports omit private model names, detailed hardware information and custom prompt fingerprints. Inspect them before sharing.'
      ],
      [
        'When Meridian makes a connection',
        'Connect Ollama reads local model information on 127.0.0.1 port 11434. While connected, opening the Library or Lab can refresh that information. A confirmed download checks the model manifest at registry.ollama.ai and asks Ollama to retrieve model files. Meridian cannot control network activity or logs of Ollama, the operating system or the webview. External links open in your browser. The sites you contact can see your IP address and the requested resource. Meridian includes no advertising or usage analytics.'
      ],
      [
        'How long records stay',
        'History and comparisons stay on this device until removed. There is no automatic expiry for saved results. Uninstalling the Windows app preserves the profile, exported files and Ollama models. Removing a record does not securely erase disk space or remove copies from backups. Protect the profile and exported files with your account and device security settings.'
      ],
      [
        'What others can see in reports',
        'A single-run report can identify a matched public model and its digest. Desktop comparison reports use numbered slots and omit model names and fingerprints. Settings, software versions, operating system family, timings, token counts and scores may remain. These details can still identify a test. Review the preview before saving a copy.'
      ],
      [
        'Your controls',
        'Stop disconnects Meridian and leaves the separate Ollama service in place. Resetting preferences leaves history, saved comparisons and model files untouched. Deleting a comparison preserves its runs. Deleting a run also removes linked comparisons after a separate review. Previously exported files and independent backups remain outside Meridian. Local files rely on the protections of your account and device.'
      ]
    ]
  },
  security: {
    title: 'Security Notice',
    sections: [
      [
        'Verify the source',
        'Check the release, platform, filename and publisher. Compare the full SHA-256 checksum against a trusted value before extracting a package. A verified source commit does not sign the executable. The Windows installer and test ZIP are unsigned. Stop on a security warning or an unexpected request for administrator access. Keep protections enabled.'
      ],
      [
        'If a check fails',
        'Stop if a file is missing, the worker has changed or the system warns about a download. Keep the original data safe. Obtain a matching package from the official project.'
      ],
      [
        'Updates and local access',
        'Use only a complete package from the project. Meridian does not install updates automatically. Close the app and back up your profile before changing versions. Keep the local Ollama port private. The worker check detects changed files but cannot protect a compromised computer.'
      ],
      [
        'Report a concern',
        'Use the project’s Security page on GitHub to report a vulnerability privately. If private reporting is unavailable, ask the maintainer for a secure contact without describing the issue publicly. Never attach credentials, private prompts, profile folders or unredacted logs.'
      ]
    ]
  },
  mit: { title: 'MIT Licence', sections: [], notices: [['Meridian Inference Lab', project]] },
  third: {
    title: 'Third-Party Licence Notices',
    sections: [
      [
        'Included components',
        'This interface uses Svelte, Lucide, Google Sans Flex and Google Sans Code. Tauri and its plugins provide native integration. The worker uses Python and SQLite and is built with PyInstaller. Windows packages include LICENSE.txt, THIRD-PARTY-NOTICES.txt, component source information in SOURCES.txt and the build input inventory build-inputs.cdx.json. The installer uses NSIS. Check notices for the exact build before redistribution.'
      ],
      [
        'Separate model licences',
        'Model weights are separate from Meridian. The offline copies below correspond to licence files from four listed Ollama manifests. Review the current conditions and any linked policies for the exact variant. A changed local digest may refer to a different release.'
      ]
    ],
    notices: [
      ['Google Sans Flex', sans],
      ['Google Sans Code', code],
      ['Lucide', lucide],
      ['Svelte', svelte],
      ...modelNotices
    ]
  },
  limits: {
    title: 'Disclaimer and Limitations',
    sections: [
      [
        'What a run tells you',
        'A benchmark describes this workload on this computer at this time. Changes in background activity, software, device placement or cooling can change the result. Short tests cannot predict general ability or sustained performance. A first output frame can contain thinking or multiple tokens. A placement snapshot cannot prove continuous GPU use.'
      ],
      [
        'How to read a score',
        'Exact Check V1 ignores case and normalises comma spacing. Strict Check V1 trims outer whitespace and requires exact case, punctuation and internal spacing on 18 prompts. Only complete visible answers with a normal stop qualify. Check eligible coverage alongside the score. Other workloads are ungraded.'
      ],
      [
        'Comparisons and suggestions',
        'Paired differences describe observed repeats. They cannot establish statistical significance or a universal winner. Fit labels use provisional memory allowances for short contexts. Check the actual settings and verify with a small local run. A missing measurement is unknown. A dash does not mean zero.'
      ]
    ]
  },
  help: {
    title: 'Help & Support',
    sections: [
      [
        'Windows setup',
        'Use Windows 11 x64 with WebView2 Runtime and the Visual C++ v14 x64 runtime. Setup installs only for your Windows account. The ZIP labelled Windows test build uses separate history. Neither package installs Ollama or downloads a model.'
      ],
      [
        'Connect a model',
        'Start Ollama on this computer. Use Connect Ollama and review both documents. Open Model Library to refresh the inventory or choose a model. A guided installation walkthrough is available in Learning Hub.'
      ],
      [
        'Start a short test',
        'Choose an installed model in Benchmark Lab. Review Quick Check V1 for timing or Exact Check V1 for a small answer check. Review the number of requests before starting.'
      ],
      [
        'Recover a run',
        'Check Benchmark Results before retrying. If the worker closed unexpectedly, allow up to 45 seconds for its reservation to expire. Committed trials remain in history. Avoid starting a second copy against the same profile.'
      ],
      [
        'Check local storage',
        'Open Settings, then Recovery and updates. Choose “Check local profile” to see whether Meridian can read preferences and list saved records. The check cannot repair a database. If it fails, preserve the closed data folder and check free space and access before retrying.'
      ],
      [
        'Find your Windows data',
        'The installed app uses LocalInferenceLab under your local app data folder and com.ahmetrida.meridian for webview data. The test build uses MeridianValidation/LocalInferenceLab and com.ahmetrida.meridian.validation. Close Meridian before backing up these folders. Never send them to support.'
      ],
      [
        'Get help',
        'For an ordinary problem, use Issues on the project’s GitHub page. Include the operating system, Meridian version and what you expected to happen. Issues are public. Leave out names, local paths, private prompts and credentials. For sensitive problems, follow the Security Notice.'
      ]
    ]
  }
}
