import { notices as modelNotices } from './modelTerms'
import project from '../../../LICENSE?raw'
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
        'Meridian Inference Lab is an independent, free and open-source application. Local AI requires no subscription or account. The project is provided under the MIT licence, including its warranty limitations.'
      ],
      [
        'Separate software',
        'Ollama, downloaded models and operating system components have their own terms. Check the exact model and publisher before downloading or using a variant. You are responsible for permissions, data costs and device resources.'
      ],
      [
        'Distribution and updates',
        'Obtain releases from the official project. Check the package identity and integrity before installation. Updates require a separate decision. Keep a protected backup of important local data.'
      ]
    ]
  },
  usage: {
    title: 'Usage Conditions',
    sections: [
      [
        'Before running a model',
        'Use only models and input you have permission to process. Check the licence and acceptable-use conditions for the exact variant. Follow organisational requirements on managed devices.'
      ],
      [
        'Protect sensitive information',
        'Treat prompts, local model names and reports as potentially sensitive. Ollama processes prompts outside Meridian. Inspect its settings and logs. Review an export before sharing it.'
      ],
      [
        'Check the response',
        'Outputs can contain mistakes, harmful content or unsafe instructions. Verify advice independently. Never run an unfamiliar command just because a model suggested it.'
      ],
      [
        'Respect the device',
        'Large models and long tests can consume memory, storage, power and cooling capacity. Save other work and stop if the device becomes unstable.'
      ]
    ]
  },
  privacy: {
    title: 'Privacy Policy',
    sections: [
      [
        'What stays here',
        'The desktop webview stores preferences, agreement version and lesson progress locally. Local benchmark history uses the existing LocalInferenceLab SQLite database. Stored fields include timestamps, model names, identifiers, device details, settings, prompt fingerprints, counters and trial outcomes. With recording enabled, measured requests can include system CPU and RAM observations and a final Ollama snapshot. Transfer status is stored separately. Run titles and saved comparison names, ordered references and method versions are stored beside history when you first use them.'
      ],
      [
        'Prompts and answers',
        'Custom drafts stay in memory while editing. Tests send prompts to local Ollama. Meridian does not write custom prompt text, answers or thinking text into native benchmark history. The runtime has its own privacy settings. Shared reports remove custom model names, detailed hardware information and custom prompt fingerprints. Inspect them before sharing.'
      ],
      [
        'When Meridian makes a connection',
        'Connect Ollama reads local model information on 127.0.0.1 port 11434. While connected, opening the Library or Lab can refresh that information. A confirmed download contacts registry.ollama.ai and asks Ollama to retrieve model files. External links open in your browser. The sites you contact can see your IP address and the requested resource. Meridian includes no advertising or usage analytics.'
      ],
      [
        'How long records stay',
        'History and comparisons stay on this device until removed. There is no automatic expiry for saved results. Removing a record does not securely erase disk space or remove copies from backups. Protect the profile and exported files with your account and device security settings.'
      ],
      [
        'What others can see in reports',
        'A desktop report can include a matched public model name and digest, the operating system family, software versions, settings, token counts, timings and score coverage. These details can still identify a test. Review the preview before saving a copy.'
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
        'Check the release, platform, filename and publisher. Compare the full SHA-256 checksum against a trusted value before extracting a package. A verified source commit does not sign the executable. The Windows test executable is unsigned. Stop on a security warning and leave protections enabled.'
      ],
      [
        'If a check fails',
        'Stop if a file is missing, the worker has changed or the system warns about a download. Keep the original data safe. Obtain a matching package from the official project.'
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
        'This interface uses Svelte, Lucide, Google Sans Flex and Google Sans Code. Tauri and its plugins provide native integration. The worker uses Python and SQLite and is built with PyInstaller. The Windows test ZIP includes LICENSE.txt, THIRD-PARTY-NOTICES.txt and the build input inventory build-inputs.cdx.json. Check the notices for the exact build before distribution.'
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
        'A benchmark describes this workload on this computer at this time. Changes in background activity, software, device placement or cooling can change the result. Short tests cannot predict general ability or sustained performance.'
      ],
      [
        'How to read a score',
        'Exact Check V1 ignores case and normalises comma spacing. Strict Check V1 trims outer whitespace and requires exact case, punctuation and internal spacing on 18 prompts. Only complete visible answers with a normal stop qualify. Check eligible coverage alongside the score. Other workloads are ungraded.'
      ],
      [
        'Comparisons and suggestions',
        'Paired differences describe observed repeats. They cannot establish statistical significance or a universal winner. Fit labels use provisional memory allowances for short contexts. Check the actual settings and verify with a small local run.'
      ]
    ]
  },
  help: {
    title: 'Help & Support',
    sections: [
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
        'Get help',
        'For an ordinary problem, use Issues on the project’s GitHub page. Include the operating system, Meridian version and what you expected to happen. Issues are public. Leave out names, local paths, private prompts and credentials. For sensitive problems, follow the Security Notice.'
      ]
    ]
  }
}
