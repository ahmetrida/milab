"""Only the native supervisor launches this private entry point."""

from localinferencelab.worker import main

if __name__ == "__main__":
    main()
