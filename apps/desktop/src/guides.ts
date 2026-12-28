export const guides = [
  {
    name: 'Install Ollama',
    description: 'Prepare the service that runs local models.',
    icon: 'CloudDownload',
    steps: [
      [
        'Check your device',
        'Look for an existing installation first. Run the command below in a terminal to see whether Ollama is available. You’ll need enough free space for the application, the model and its working files. The model stays separate from Meridian.',
        'ollama --version'
      ],
      [
        'Go to the official source',
        'Choose the release for your system and processor. Read the current system requirements, licence and download size. Check network and storage costs before you continue.',
        'download'
      ],
      [
        'Review the package',
        'Check the download location, file name, publisher and any available checksum against the release. A valid checksum establishes file identity. You still need to trust the source. Keep device protection on.'
      ],
      [
        'Install for your system',
        'Use the method recommended by the publisher. Review the permission request before continuing. On a managed computer, ask the administrator if installation is restricted.',
        'platform'
      ],
      [
        'Verify the service',
        'Start Ollama. The command below lists your local models. An empty table is fine. If the service is unreachable, use Ollama’s supported startup steps and review the service address. Meridian uses 127.0.0.1 on port 11434.',
        'ollama list'
      ],
      [
        'Connect and review privacy',
        'Open Meridian with the local launcher. Read the terms in Connect Ollama and check the connection. Review network settings in Ollama separately. Only local text models can run here.',
        'connect'
      ]
    ]
  },
  {
    name: 'Install a model',
    description: 'Review a specific variant, size and source.',
    icon: 'Layers',
    steps: [
      [
        'Choose an exact variant',
        'Inspect the tag, file size, capabilities and licence. A different size or quantisation can change the memory needed for the same task. Keep room for temporary files.',
        'model'
      ],
      [
        'Choose a route',
        'If the model already appears as installed, reuse it. Where available, Review download in Model Library verifies a registry manifest and checks the likely storage volume. You can also follow the official Ollama instructions.',
        'library'
      ],
      [
        'Check the download',
        'For a manual installation, first check the current tag and licence at the source. This terminal command asks Ollama to download the chosen variant. If you already approved a transfer in Meridian, wait for that operation to finish.',
        'pull'
      ],
      [
        'Check the result',
        'Refresh Model Library. Inspect the installation, tag and identity. An interrupted transfer may still be active in Ollama. Check the service before trying again.',
        'ollama list'
      ],
      [
        'Run a short test',
        'Start with Quick Check V1 in Benchmark Lab. Look for completed requests and visible answers before using a larger workload.',
        'test'
      ]
    ]
  },
  {
    name: 'Use an existing model',
    description: 'Find a model already stored by Ollama.',
    icon: 'PackageCheck',
    steps: [
      [
        'Check the local runtime',
        'Verify that the model belongs to the Ollama installation running on this computer. Other applications can maintain independent stores. A remote model cannot be used for a local benchmark.',
        'connect'
      ],
      [
        'Inspect the names',
        'Look at the first column in the list. Note the full tag, including any variant after the colon. Do not rely on the display name alone.',
        'ollama list'
      ],
      [
        'Refresh the library',
        'Refresh the Model Library, then choose Installed. Review the exact tag and choose Use in Lab. Verify the source if the installed identity differs from the listed variant.',
        'library'
      ],
      [
        'If a model is missing',
        'Check your account, storage location and active Ollama service. If your model uses another tool or format, confirm compatibility with Ollama first.',
        'support'
      ]
    ]
  },
  {
    name: 'Customise a local model',
    description: 'Create a separate configuration with a Modelfile.',
    icon: 'FileCode',
    steps: [
      [
        'Choose a base model',
        'Use a trusted local base whose licence permits the intended use. A Modelfile defines configuration. The underlying weights stay unchanged. Choose a new, unused name.',
        'model'
      ],
      [
        'Write a Modelfile',
        'Save this minimal starting point as plain text in a new folder. Review the FROM tag. You can change settings using the official reference. Keep private details and credentials out of instructions.',
        'file'
      ],
      [
        'Check before creating',
        'Inspect every path and template. Use ollama list to check that the new name is free. The following command reads the reviewed Modelfile from the current folder and creates a separate entry. Edit the new name if necessary.',
        'ollama create my-local-variant -f Modelfile'
      ],
      [
        'Test separately',
        'Refresh the library, inspect the new identity and run the same short test on both variants. Keep the original model until you have verified the result.',
        'library'
      ]
    ]
  },
  {
    name: 'Import model weights',
    description: 'Check file origin, licence and compatibility.',
    icon: 'FileUp',
    steps: [
      [
        'Establish trust',
        'Confirm the model publisher, original release, permissions and expected file identity. Avoid weights bundled with untrusted executables, installers or loading scripts.'
      ],
      [
        'Check supported formats',
        'Use the current Ollama import guide to confirm the model architecture, format and available memory. Import takes place in Ollama. Meridian reads its inventory afterward.',
        'import'
      ],
      [
        'Verify before loading',
        'Verify the full digest against an independently trusted publication. Scan the file with your normal security tools. Discard mismatches and obtain a fresh verified copy.'
      ],
      [
        'Create a separate entry',
        'Read the current import instructions before preparing a Modelfile. Check every file reference and choose a distinct tag. Leave existing working models intact.',
        'import'
      ],
      [
        'Verify and recover',
        'Confirm the new entry using ollama list and refresh Model Library. Test a small workload. If the model fails to load, return to a working model while you check compatibility and storage.',
        'library'
      ]
    ]
  },
  {
    name: 'Verify Meridian',
    description: 'Check the package before opening it.',
    icon: 'ShieldCheck',
    steps: [
      [
        'Identify the build',
        'Check who supplied the files. Project releases and independently built packages can differ. For a project release, review the project’s release notes, supported platforms and package details.',
        'releases'
      ],
      [
        'Verify the package',
        'Where the publisher provides hashes, compare the complete digest and verify the source separately. Keep the files from the same package together. A local checksum alone cannot verify the publisher.'
      ],
      [
        'Respect device protection',
        'If the operating system blocks an application or shows an unexpected publisher, stop and check the original source. Leave security controls in place.'
      ],
      [
        'Open the application',
        'Open the verified Meridian application from its complete installation folder. Keep the bundled worker alongside the app. If a file is missing or has changed, stop and obtain a clean copy from the official project.'
      ]
    ]
  }
]
