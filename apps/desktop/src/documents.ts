import { notices as modelNotices } from './modelTerms'
import project from '../../../LICENSE?raw'
import windowsTerms from '../windows/notices/python-windows-conditions.txt?raw'
import sans from '../assets/GoogleSansFlex-OFL.txt?raw'
import code from '../assets/GoogleSansCode-OFL.txt?raw'
import lucide from '../assets/Lucide-LICENSE.txt?raw'
import svelte from '../assets/Svelte-LICENSE.txt?raw'

// These paragraphs also appear above the original conditions in the portable first-use review.
export const componentTerms = [
  'I distribute the Windows packages with Python libraries that contain Microsoft Distributable Code. The conditions below apply to those Microsoft components only. They do not change your rights in Meridian under the MIT licence.',
  'Keep Microsoft’s notices intact. Do not imply Microsoft endorsement. Distribute this code only for Microsoft operating systems, run-time technologies or application platforms. Never include it in malicious, deceptive or unlawful programs. If you redistribute this code, require distributors and external end users to agree to terms that protect the code at least as much as Microsoft requires.'
]
export const windowsNotice = ['Python for Windows · Additional conditions', windowsTerms]

export const documents: Record<string, { title: string; sections: string[][]; notices?: string[][] }> = {
  terms: {
    title: 'General Terms and Conditions',
    sections: [
      [
        'My role and your rights',
        'I, Ahmet Rida, maintain Meridian Inference Lab at github.com/ahmetrida/milab. I provide Meridian under the MIT licence. You can use local AI without a Meridian account or subscription. These notes preserve your MIT rights and any rights the law does not allow you to waive.'
      ],
      [
        'What you choose',
        'You can read all eight documents in the review ZIP before running either Windows package. Setup asks you to review the Windows conditions before installation. The Windows test build asks separately before it first opens test history. If you do not agree, close the review and leave that package unused.'
      ],
      [
        'Connecting to Ollama',
        'You can review saved results without connecting. To connect, review these terms and the Usage Conditions. Meridian remembers this revision locally after a successful connection. A connection does not authorise a download, a benchmark or an update.'
      ],
      [
        'Separate software',
        'Ollama, models and operating system components have their own terms. My licence does not grant rights to third-party models. Check the exact variant, licence and intended use before you proceed.'
      ],
      [
        'Warranty and liability',
        'I provide Meridian as is. The MIT Licence sets out the warranty disclaimer and limits of liability. Those limits apply only to the extent permitted by law. I cannot guarantee that a model will fit, that its answers are correct or that a test will be free of interruption.'
      ],
      ['Windows components', componentTerms[0]],
      ['If you share a Windows package', componentTerms[1]]
    ],
    notices: [windowsNotice]
  },
  usage: {
    title: 'Usage Conditions',
    sections: [
      [
        'Before your first run',
        'I, Ahmet Rida, designed Meridian to help you compare local models. Use only inputs, software and models you have permission to use. Check the publisher’s licence and acceptable-use policy for your exact model, including any restrictions on commercial use. Follow applicable law and your organisation’s rules.'
      ],
      [
        'Protect your data',
        'Start with the built-in prompts. Keep credentials, private records and confidential work out of tests. Check Ollama’s cloud settings and logs before sending a prompt. Review each report before sharing it.'
      ],
      [
        'Check the answer',
        'A model can produce false information, harmful content or unsafe instructions. Verify important claims independently. Never run a command just because a model suggested it. A benchmark score cannot establish that an answer is safe to use.'
      ],
      [
        'Plan for resource use',
        'Check download size, data charges, free space and available memory. Save other work before a long test. Models can use substantial power and generate heat. Stop if your device becomes unstable. Meridian keeps saved trials when you stop. Ollama may still finish a request.'
      ]
    ]
  },
  privacy: {
    title: 'Privacy Policy',
    sections: [
      [
        'What I receive',
        'I, Ahmet Rida, do not receive your desktop benchmark history through Meridian. I include no advertising or usage analytics in the app. If you contact me, I receive what you send, including your address if you use email. The browser workspace and command line have separate export options, including private JSON with answer text.'
      ],
      [
        'What stays on this device',
        'The desktop stores your preferences, agreement revision, optional default model and lesson progress locally. The Windows test build saves the accepted revision as a checksum in the MeridianValidation folder. That file contains no name or account identifier. Resetting preferences leaves it in place. Transfer status is stored separately.'
      ],
      [
        'What history contains',
        'The LocalInferenceLab SQLite database stores times, model names, identifiers, device details, settings, prompt fingerprints, counters and outcomes. Optional measurements include CPU and RAM readings and an Ollama snapshot. Run titles, saved comparison names, ordered references and method versions are kept alongside history.'
      ],
      [
        'Prompts and answers',
        'Drafts stay in memory while you edit. Running a test sends prompts to the local Ollama service. Meridian omits raw prompts, answers and thinking text from native benchmark history. Ollama has its own logging and cloud settings. A prompt fingerprint can still reveal a match with known text.'
      ],
      [
        'When a connection is made',
        'Connect Ollama reads the local service at 127.0.0.1 on port 11434. The Model Library and Benchmark Lab can refresh that list while connected. A confirmed model download checks registry.ollama.ai and asks Ollama to retrieve files. The registry can see your IP address and the requested model.'
      ],
      [
        'Other services',
        'External links open in your browser. The sites you visit can see your IP address and request. I cannot control the network traffic, logs or retention policies of Ollama, WebView2, your operating system, email provider or GitHub. Check their settings before relying on offline use.'
      ],
      [
        'What a report can reveal',
        'Desktop exports omit private model names, local titles, detailed hardware information and custom prompt fingerprints. A single-run report can identify a matched public model and its digest. Comparison reports use numbered slots and omit model names and fingerprints. Settings, versions, operating system family, timings, token counts and scores can still identify a test.'
      ],
      [
        'What you can remove',
        'History has no automatic expiry. Deleting a comparison keeps its runs. Deleting a run also removes linked comparisons after review. Resetting preferences keeps history and models. Uninstalling the Windows app preserves the profile. Removing a record cannot securely erase the disk, exported reports, backups or other programs’ logs.'
      ],
      [
        'Your choices and questions',
        'Stop Meridian disconnects the app and leaves Ollama running. Protect the profile with your account and device security settings. For privacy questions about something you sent me, email me at contact@ahmetrida.com. Describe the request without sending the data again.'
      ]
    ]
  },
  security: {
    title: 'Security Notice',
    sections: [
      [
        'Check the download',
        'I, Ahmet Rida, provide these Windows builds for testing. The installer and the app in the ZIP are unsigned. Check the source revision, platform and filename at github.com/ahmetrida/milab. Compare all 64 characters of the SHA-256 checksum with the matching build record before opening the file.'
      ],
      [
        'When to stop',
        'A matching checksum identifies the file. A verified Git commit covers source history. Neither proves that a Windows publisher signed the program. Stop if a file differs, a security tool warns or setup asks for administrator access. Keep SmartScreen and antivirus enabled.'
      ],
      [
        'Protect your computer',
        'Keep the Ollama port private. Use a complete package from the project. Meridian checks the worker files before starting the worker. If that check fails, keep your data safe and obtain a fresh, matching package. A file check cannot protect an already compromised device.'
      ],
      [
        'Before changing versions',
        'Meridian does not install updates automatically. Close every copy of the app. Back up your full profile and keep it private. Avoid opening a newer database in an older build.'
      ],
      [
        'Tell me privately',
        'Use Report a vulnerability on the project’s GitHub Security page. If that option is unavailable, email contact@ahmetrida.com to ask me for a private channel. Leave the technical details out of that email. Keep unresolved issues private. Never attach credentials, raw logs, prompts or profile folders.'
      ]
    ]
  },
  mit: {
    title: 'MIT Licence',
    sections: [
      [
        'Your permission to use Meridian',
        'I, Ahmet Rida, license Meridian under the MIT terms below. Keep the copyright and permission notice with copies or substantial portions of the software. Third-party components have their own notices.'
      ]
    ],
    notices: [['Meridian Inference Lab', project]]
  },
  third: {
    title: 'Third-Party Licence Notices',
    sections: [
      [
        'Where to find the terms',
        'I, Ahmet Rida, include the licence files with each Windows package. Read LICENSE.txt for Meridian, THIRD-PARTY-NOTICES.txt for dependencies and SOURCES.txt for source links and checksums. The file build-inputs.cdx.json also lists tools used during the build. Keep the relevant notices with any copy you share.'
      ],
      [
        'What the packages use',
        'Svelte, Lucide, Google Sans Flex and Google Sans Code provide the interface. Tauri and its plugins connect it to the desktop. The worker uses Python and SQLite and is built with PyInstaller. The installer uses NSIS. The WebView2 loader has separate notices. Windows packages require WebView2 and Visual C++ runtimes on your PC.'
      ],
      [
        'Before redistributing',
        'Review the Windows conditions in General Terms and Conditions and each applicable licence. Preserve required notices and source availability. If an archive link fails, tell me the package name and version at support@ahmetrida.com. You do not need to send your profile.'
      ],
      [
        'Models are separate',
        'I do not bundle Ollama or model weights. The model notices below come from four reviewed Ollama manifests. Tags can change. Check the current licence, use restrictions and exact model version before downloading, using or sharing a model.'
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
        'What I can tell you',
        'I, Ahmet Rida, provide Meridian to measure a particular workload on your computer. A result describes that run. It cannot certify quality, security, fitness for a particular purpose or future performance. The MIT Licence explains the warranty and liability limits, subject to applicable law.'
      ],
      [
        'Read the counts first',
        'A completed request can end at its output limit. Only a visible, complete answer with a normal stop qualifies for grading. Zero correct out of nine eligible answers is a score. Zero eligible answers means there is no score.'
      ],
      [
        'What the keys check',
        'Exact Check V1 ignores case and normalises comma spacing. Strict Check V1 trims outer whitespace and requires exact case, punctuation and internal spacing on 18 prompts. Other workloads are ungraded. A matching answer on a small set says little about unrelated tasks.'
      ],
      [
        'What changes a timing',
        'Background work, model placement, cooling, caches and software versions can change a result. The first output frame may contain thinking or several tokens. A snapshot cannot prove continuous GPU use. A dash means the measurement is unavailable.'
      ],
      [
        'Compare with care',
        'Paired differences describe the observed repeats. They do not establish statistical significance. Changing an output limit can shorten a run by cutting off its answers. Check exclusions, settings and eligible counts together. Hardware fit is an estimate for short contexts. Start with a small test.'
      ]
    ]
  },
  help: {
    title: 'Help & Support',
    sections: [
      [
        'Choose your Windows build',
        'I, Ahmet Rida, provide two Windows 11 x64 test options. Setup installs Meridian for your account and uses ordinary history. The ZIP labelled Windows test build keeps separate history. Both need WebView2 Runtime and Visual C++ v14 x64 Runtime. Neither installs Ollama or downloads a model for you.'
      ],
      [
        'Run a short test',
        'Start Ollama locally. Choose Connect Ollama and review both documents. In Benchmark Lab, choose an installed model. Try Quick Check V1 for timing or Exact Check V1 for a short answer check. Review the request count before you start. Learning Hub includes a setup guide.'
      ],
      [
        'Recover saved work',
        'Open Benchmark Results before retrying. If the worker stopped unexpectedly, allow up to 45 seconds for recovery. Saved trials remain in history. Avoid running two builds against the same profile.'
      ],
      [
        'Check local storage',
        'In Settings, open Recovery and updates and choose Check local profile. This checks access to preferences and saved lists. It cannot repair a database. If it fails, close Meridian, preserve the data folder and check free space and permissions.'
      ],
      [
        'Find your Windows data',
        'Under your local app data folder, the installer uses LocalInferenceLab and com.ahmetrida.meridian. The test ZIP uses MeridianValidation/LocalInferenceLab and com.ahmetrida.meridian.validation. Close Meridian before backing up these folders. Never send them to support.'
      ],
      [
        'Contact me',
        'For help, email support@ahmetrida.com. For general questions, use contact@ahmetrida.com or visit ahmetrida.com. Include the app version, operating system, step and expected result. I offer support as time permits, without a guaranteed response time. GitHub Issues are public. Keep personal details and private paths out of reports. For vulnerabilities, follow the Security Notice.'
      ]
    ]
  }
}
