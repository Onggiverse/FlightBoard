# Build guide

From a box of parts to planes on your display. Putting it together takes about 15 minutes. After that the Pi sets itself up, which takes up to an hour on a Pi 2 and needs nothing from you. There is no soldering.

**Skip to what you need**

| You want to | Go to |
|---|---|
| Know what to buy | [1. What you need](#1-what-you-need) |
| Find a shop | [2. Where to get it](#2-where-to-get-it) |
| Set up the Pi, starting with an empty card | [3A. The ready-made card](#3a-the-ready-made-card) |
| Use a Pi that already runs Raspberry Pi OS | [3B. A Pi you already use](#3b-a-pi-you-already-use) |
| Use a receiver you already have, without a second radio | [Use a receiver you already have](#use-a-receiver-you-already-have) |
| Connect everything | [4. Put it together](#4-put-it-together) |
| Know what the display should show | [5. First start](#5-first-start) |
| Tell the board where you live | [6. Set your location](#6-set-your-location) |
| Get more planes | [7. Place the antenna](#7-place-the-antenna) |
| Fix a problem | [If something is wrong](#if-something-is-wrong) |

## 1. What you need

| Part | What to look for |
|---|---|
| **Raspberry Pi** | Pi 2, 3, 4, 5 or Zero 2 W. The first Pi Zero, Zero W and Pi 1 do not work. New to this? A Pi 4 has Wi-Fi and full-size USB sockets, and is fast |
| **Power supply** | The one made for your Pi. See the table below. A phone charger often causes trouble |
| **microSD card** | 8 GB or larger, from a known brand |
| **USB radio dongle** | One with the RTL2832U chip, such as the RTL-SDR Blog V3 |
| **Antenna** | One that works at 1090 MHz, with a plug that fits the dongle. Some dongles come with one |
| **TV or monitor** | Any with HDMI |
| **HDMI cable** | See the table below for the plug your Pi needs |
| **Network** | A cable to your router, or Wi-Fi if your Pi has it |
| **A computer with a card reader** | Only to write the card. Windows, Mac or Linux |

You also need a phone or computer on the same home network, to set your location.

**Do you already receive aircraft at home?** Then skip the dongle and the antenna. See [Use a receiver you already have](#use-a-receiver-you-already-have).

### Power and cables for each Pi

| Model | Power supply | HDMI plug on the Pi | Network |
|---|---|---|---|
| **Pi 2 B** | Micro-USB, 5 V 2.5 A | Full size | Cable only, or a USB Wi-Fi adapter |
| **Pi 3 B, 3 B+** | Micro-USB, 5 V 2.5 A | Full size | Cable or Wi-Fi |
| **Pi 3 A+** | Micro-USB, 5 V 2.5 A | Full size | Wi-Fi |
| **Pi 4 B** | USB-C, 5 V 3 A (15 W) | Micro-HDMI | Cable or Wi-Fi |
| **Pi 5** | USB-C, 5 V 5 A (27 W) | Micro-HDMI | Cable or Wi-Fi |
| **Zero 2 W** | Micro-USB, 5 V 2.5 A | Mini-HDMI | Wi-Fi, 2.4 GHz only |

The Zero 2 W also needs a micro-USB OTG adapter for the dongle.

Only the Pi 2 has been tried on real hardware so far. [Compatibility](README.md#compatibility) has the details, and a longer list of dongles.

### Useful extras

- **A case**, to keep dust and fingers off. Choose one with openings for air.
- **A USB extension cable**, so the dongle can sit away from the Pi and the antenna closer to a window.

## 2. Where to get it

Anything you already own from the list above is fine. Shops change their stock, so check before you order.

| Part | Where |
|---|---|
| **Raspberry Pi, power supply, case, HDMI cable** | Open the part on [raspberrypi.com](https://www.raspberrypi.com/products/) and choose **Buy now** to see approved shops in your country. The [micro-USB power supply](https://www.raspberrypi.com/products/micro-usb-power-supply/) fits a Pi 2, 3 and Zero 2 W |
| **Dongle and antenna together** | [RTL-SDR Blog store](https://www.rtl-sdr.com/store): the **RTL-SDR Blog V3 with Dipole Antenna Kit**. The easiest choice, because the antenna fits and can be set to the right length |
| **Dongle only** | The same store, or a NESDR from [Nooelec](https://www.nooelec.com/store/sdr.html) |
| **Antenna made for aircraft** | [Nooelec 1090 MHz antenna](https://www.nooelec.com/store/1090mhz-ads-b-antenna-5dbi-sma.html), or another one sold for "ADS-B 1090 MHz" |
| **microSD card, network cable** | Any electronics shop |

Before you buy a dongle:

- **Watch out for copies.** RTL-SDR Blog says most other sellers of its dongles on marketplaces sell fakes. Start from the links on its own store page.
- **Choose the V3, not the V4L.** The maker says the newer V4L needs a driver update, and it has not been tried with this board. The older V4 works but is no longer made.
- **Match the plug.** Most current dongles have an **SMA** socket, the small screw-on kind. Old TV dongles often have a smaller push-in **MCX** socket and need an MCX-to-SMA adapter.

## 3. Set up the Pi

The Pi has no storage of its own. Everything goes on the microSD card, and you prepare that on your computer.

| | [A. The ready-made card](#3a-the-ready-made-card) | [B. A Pi you already use](#3b-a-pi-you-already-use) |
|---|---|---|
| Best for | A new or empty card | A Pi that already runs Raspberry Pi OS Lite, or if you want to sign in to it |
| Typing commands | None | One |
| Signing in with SSH | Not possible | Yes |
| What is on the card now | Erased | Stays |

Both install the newest version, and the board then keeps itself up to date.

### 3A. The ready-made card

**This erases the card.**

1. On your computer, download `flight-board.img.xz` from the [newest release](https://github.com/MikeBengtson/flight-board/releases/latest). There is no need to unpack it.
2. Install [Raspberry Pi Imager](https://www.raspberrypi.com/software/) and open it.
3. Put the microSD card in your computer.
4. In Imager, choose your Pi model. For the operating system, scroll to the bottom, choose **Use custom**, and pick the file you downloaded.
5. Choose the card. Check its size, so that you don't erase another drive.
6. If Imager offers to change settings, skip that. Then write the card and wait until it has been checked.
7. **Using a network cable?** Take the card out and go to [Put it together](#4-put-it-together).

**For Wi-Fi**, do this before the card goes in the Pi:

1. Take the card out of the computer and plug it back in. A small drive called `bootfs` appears. If Windows offers to format another drive, choose **Cancel**.
2. Open `flight-board.txt` on that drive with any text editor.
3. Type your network's name after `wifi_name =` and its password after `wifi_password =`. Outside the United States, change `wifi_country` to your two-letter country.
4. Save the file and eject the card.

The Pi removes the password from that file once it has joined. Everything else in the file can stay as it is.

This card has no username, so nobody can sign in to it, including you. If you want to, use way B or the [card kit](card/README.md#prepare-the-card).

### 3B. A Pi you already use

This needs **Raspberry Pi OS Lite** based on Debian 13 (trixie), from November 2025 or later.

**If you still have to write that card:**

1. Open [Raspberry Pi Imager](https://www.raspberrypi.com/software/) and choose your Pi.
2. Choose **Raspberry Pi OS (other)**, then **Raspberry Pi OS Lite**. A Pi 2 needs the 32-bit one.
3. Choose your card. Imager then asks for settings: a name for the Pi, a username and password, your time zone, and Wi-Fi if you use it. Under **Remote access**, turn on SSH.
4. Write the card, [put everything together](#4-put-it-together), and wait a few minutes for the first start.

**Then install the board:**

1. Sign in to the Pi. From a computer on the same network, use your own username and Pi name:

   ```bash
   ssh pi@flightpi.local
   ```

2. Run this on the Pi:

   ```bash
   curl -fsSL https://github.com/MikeBengtson/flight-board/releases/latest/download/install.sh | bash
   ```

3. Answer what it asks. It asks only for what is missing:

   | Question | When it asks |
   |---|---|
   | Your Pi password | If the Pi wants it for administrator work |
   | Wi-Fi name, password and country | Only if the Pi has no internet |
   | A name for the Pi | Only if it still has the standard name, `raspberrypi` |
   | A receiver you already have | If none is chosen yet and none runs on this Pi. Press Enter to use a radio in this Pi |

A Pi with no internet can't fetch that command. Connect a cable, or copy this project onto it and run `./install.sh` from its folder.

The board goes in `/opt/flight-board`. Running the command again is safe: your settings and logbook stay.

<details><summary>A Pi with a desktop, showing the board in a browser</summary>

Download this project onto the Pi, then run `./install-desktop.sh` and `./install-receiver.sh` from its folder. This kind asks for your latitude and longitude, does not update itself, and its admin page can't restart the Pi. To open it from a phone, set `host = "0.0.0.0"` in `config.toml` and restart the board.
</details>

### Use a receiver you already have

The board can show what another receiver hears: PiAware, ADSB.im, Ultrafeeder, tar1090 or readsb. The Pi with the board then needs no dongle and no antenna, and the radio software is not installed. Nothing is changed on the other receiver, and it keeps feeding whatever it feeds now.

**The receiver is on another device.** It has to be on the same home network.

- *Ready-made card:* before the card goes in the Pi, open `flight-board.txt` on the `bootfs` drive and type the receiver's address after `receiver =`, such as `192.168.1.50` or `piaware.local`.
- *A Pi you already use:* the installer asks. Type the address, or type `find` to look for it.
- *Later, or if you don't know the address:* on the admin page, open **Settings**, find **Receiver**, and tap **Look for a receiver at home**. It takes a few seconds. Then tap the one you want.

![Settings on a phone: Receiver, with a button to look for one at home and a place to type its address](guide/phone-receiver.jpg)

**The receiver runs on this same Pi.** Install the board with [the command](#3b-a-pi-you-already-use). It notices the receiver, uses it, and leaves its software and dongle alone. In `flight-board.txt` this is `receiver = here`.

Then follow the other steps, and leave out the antenna and the dongle. Setup is shorter, because no radio software has to be installed.

The board accepts only addresses on your home network. If the receiver stops answering, the display says so, and the board keeps trying. It never switches to online data by itself. To go back to a radio in the Pi, tap **Use own radio** in the same place. If the radio software was never installed, the **Radio** tab says how to add it.

Reading a receiver over the network has been tried. Installing the board this way on a real Pi, or next to PiAware, ADSB.im or Ultrafeeder, has not.

## 4. Put it together

Leave the power for last.

```text
  antenna ──── USB dongle ────┐
                              │ USB
                       ┌──────┴───────┐
  router ───cable──────┤ Raspberry Pi ├──────HDMI────── display
  (not for Wi-Fi)      └──────┬───────┘
                              │
                         power supply (last)
```

1. **Card:** push the microSD card into the slot, with its metal contacts facing the Pi's board.
2. **Case:** if you have one, put the Pi in it now. On some cases the card has to go in afterward.
   Using [another receiver](#use-a-receiver-you-already-have)? Skip steps 3 to 5.
3. **Antenna:** screw it onto the dongle by hand, until it is snug. Don't use a tool.
4. **Antenna length:** with the two-arm kit, fit the **short** pair of arms and push them nearly all the way in, to about 2.6 in (6.5 cm) each. Point one straight up and the other straight down. An antenna made for 1090 MHz needs no adjusting; stand it upright.
5. **Dongle:** plug it into a USB socket on the Pi. On a Zero 2 W, use the OTG adapter in the socket marked **USB**, not **PWR**.
6. **Display:** connect the HDMI cable. On a Pi 4 or 5, use the HDMI socket next to the power socket. Turn the display on and choose that input.
7. **Network:** connect the cable to your router. Skip this for Wi-Fi.
8. **Power:** plug in the power supply. The Pi has no switch and starts at once.

## 5. First start

If you used the ready-made card, wait. The display shows each step.

| When | What you see |
|---|---|
| First minutes | Text runs over the screen. The Pi may restart |
| After a few minutes | A web address and a six-digit code. You can [set your location](#6-set-your-location) now |
| Next, up to an hour on a Pi 2 | The board with **No aircraft data**. It is still installing the radio software |
| At the end | The Pi restarts once, and flights appear |

It is safe to unplug the Pi if something seems stuck. Setup carries on at the next start.

With no cable and no Wi-Fi in `flight-board.txt`, a Pi that has Wi-Fi asks for it on the display. Answer with a USB keyboard.

## 6. Set your location

The board needs this to work out how far away each plane is.

1. On a phone on the same home network, open the address on the display, or scan the **Admin** code there. It looks like `http://flightpi.local:8090/admin`.
2. Enter the six-digit code from the display. You do this once per phone.
3. Tap **Update location**, type your address, town or ZIP code, and choose the result.

You can do this while setup is still running. To fix how far around you the radar reaches, [choose the area](HELP.md#the-area-on-the-map).

While you are there, add your home airport under **Settings**, and its code will [stand out on the board](HELP.md#your-airports).

**You're done when** flights appear on the display, each with a distance. To change the look or switch to the radar, 3D airspace or stats, see the [help guide](HELP.md#the-admin-page).

## 7. Place the antenna

Where the antenna stands matters more than which one you have.

- Put it **upright**, high up, and at a window. Upstairs is better.
- Keep it away from metal, the display and the Pi.
- Aircraft signals travel in straight lines. Hills, buildings and walls block them.
- A longer antenna is not better.

The **Radio** tab on the admin page shows how far you hear in each direction. Move the antenna, wait a few minutes, and look again. [Get a better signal](HELP.md#get-a-better-signal) has a proper test for comparing places.

## If something is wrong

| What you see | Try this |
|---|---|
| Nothing on the display at all | Check the display's input and the HDMI plug. Turn the display on first, then unplug the Pi and plug it back in |
| The Pi's red light is on, nothing else happens | The Pi can't read the card. Push it in again, or [write it again](#3-set-up-the-pi) |
| **Waiting for the internet** | Check the network cable, or the Wi-Fi name and password in `flight-board.txt` |
| The address on the display doesn't open | Make sure the phone is on your home Wi-Fi, not on mobile data or a guest network |
| **No aircraft data** after setup has finished | Unplug the dongle, plug it back in, and wait a minute. Then look at the **Radio** tab. With another receiver, check that it is on |
| The board works but shows few flights | [Place the antenna](#7-place-the-antenna) |

More is under [Troubleshooting](HELP.md#troubleshooting) in the help guide.
