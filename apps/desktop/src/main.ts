import { mount } from 'svelte'
import Startup from './Startup.svelte'
import './style.css'

mount(Startup, { target: document.getElementById('app')! })
