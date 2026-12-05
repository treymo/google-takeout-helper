# Google Takeout Helper

## Install
1. Make sure Python 3 is installed as well as `pip` for python 3
1. Install ImageMagick version 7 with HEIC support.
  * uninstall default libheif (if it's older than 1.5.1.  If it's >= 1.5.1 you can skip building and installing libheif)
  * build and install [libheif-1.5.1](https://github.com/ImageMagick/libheif) manually from source. This was required for
    me on Ubuntu to build ImageMagick 7 correctly with HEIC support.
  * `sudo apt install build-essential libheif-dev`
  * Download source for ImageMagick 7
  * Uncomment all 'build-deps's in `/etc/apt/sources.list`
  * `apt-get build-dep imagemagick`
  * `./configure --with-heic`
  * `make`
  * `sudo make install`
  * `sudo ldconfig /usr/local/lib`
1. Install `libmagickwand-dev`?
1. Install Wand: `pip install Wand`

## Run the tests

From the repository root, run `python3 -m unittest discover -s tests -v`.

## Recover your photos from Google Photos

1. Download all `.zip` or `.tgz` archives for
   [*only* Google Photos data](https://takeout.google.com/settings/takeout).
   For me, selecting more than Google Photos resulted in an error. This is most
   likely because of the size of **all** of my Google data being so massive.
    *  Note: It can take hours or even days for Google to generate Zip files with
       all your data.
1. Run `./organize.py --photos_dir <directory where all your archives are>`.  For example:
   `./organize.py --photos_dir ~/Downloads/google_takeout_archives/`.  The
   script will:
    *  Find all of the takeout archives in this directory
    *  Extract the photos from these archives
    *  Offer to convert each `.HEIC` photo to a `.jpg` copy
    *  Delete every `.json` metadata file under `Takeout/Google Photos`, without
       asking
    *  Give you an option to delete the archives after to reclaim some hard
       drive space.
1. (Strongly recommended) Back up your photos somewhere else.  Google does a ton
   of work to make sure your images will never be accidentally deleted or lost.
   It's very unlikely you are willing/able/can afford to have the same
   level of reliability as Google.  I'm no expert, but I've found [this subreddit's
   wiki](https://www.reddit.com/r/DataHoarder/wiki/backups) to be a good
   starting point for learning about how to back up.

## Extract all attachments from the mail archive

1.  Download the `.mbox` archive with Gmail data
2.  Run `./organize.py --mbox_file <path to .mbox file>`

## Convert Google Maps saved lists to KML files for Organic Maps

1. Download the Google Takeout archive for the *Saved* product, and extract it.
1. Run `./organize.py --maps_lists_dir <directory that holds the list .csv files>`.
   The script writes one KML file per list to `kml/` inside that directory.
1. Import each `.kml` file into Organic Maps. Each file becomes one list.

* The `kml/` directory holds every place in the saved lists. Keep it out of git
  repositories and synced folders.
* The script converts dropped pins, the rows whose URL holds coordinates. It
  skips and prints each saved place whose URL holds a Google feature ID in place
  of coordinates.
* Starred places are in `Maps (your places)/Saved Places.json`, and Organic Maps
  [imports that file directly](https://organicmaps.app/news/2025-11-26/).
* A second import of a list creates a duplicate list in Organic Maps. Delete the
  old list before importing an updated file.
* Google Takeout does not export list icons. The script colors each Favorites
  pin red, each Want to go pin green, and each Travel plans pin blue with the
  airport icon. It matches those English list names, so a pin in any other list,
  or in a list exported under a translated name, shows the Organic Maps default.
