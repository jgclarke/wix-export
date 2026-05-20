# Wix Export tool

This tool downloads the blog posts from a Wix site into a .csv file to aid in migration evaluation. Note that this version only outputs the excerpt not the full blog post content.

Requirements:
* Python 3
* The `requests` library (install with `pip install requests` or `pip3 install requests`)
* Wix account with ability to generate an API key

To use this:
1. Generate an API key from your Wix account by going to Settings -> Headless Settings -> Manage API Key -> Generate API key (and following those instructions)
2. Go to your Wix account Dashboard, then copy your Wix site ID by looking in the browser's address bar and copy the string after `https://manage.wix.com/dashboard/` - it will be a long string of numbers and letters separated by 3 dashes
3. Download `wix_export.py` to somewhere on your local machine.
4. Open a terminal app and navigate to the folder where you downloaded the `wix_export.py` file.
5. Install the `requests` library if you don't already have it: `pip3 install requests`
6. In your terminal app, run the following command, replacing the placeholders with your actual Wix API key and site ID:

`WIX_API_KEY=your_key WIX_SITE_ID=your_site_id python3 wix_export.py`

7. You should see a progress report of the downloaded categories and posts in your terminal window followed by a message telling you the file is saved. Alternately, you may see error messages if the script can't run successfully.
