import copy
import json
import os

from yt_dlp import postprocessor

from podcasts.models import YouTubePodcast, PodcastVideoGrouping, string_cleaner, YouTubeVideo
from podcasts.views.get_thumbnails import get_thumbnails
from podcasts.views.setup_logger import Loggers
from podcasts.views.timestamps.get_timestamp import get_timestamp
from podcasts.views.update_podcast_being_processed import update_podcast_being_processed


def _json_default(obj):
    return getattr(obj, "__name__", None) or repr(obj)

def _find_uncopyable_path(obj, path):
    try:
        copy.deepcopy(obj)
        return None
    except Exception as exc:
        if isinstance(obj, dict):
            for k, v in obj.items():
                found = _find_uncopyable_path(v, f"{path}[{k!r}]")
                if found:
                    return found
        elif isinstance(obj, (list, tuple)):
            for idx, item in enumerate(obj):
                found = _find_uncopyable_path(item, f"{path}[{idx}]")
                if found:
                    return found
        return f"{path} (type={type(obj).__name__}): {exc}"

def _safe_deepcopy_dict(information, logger):
    copied = {}
    for key, value in information.items():
        try:
            copied[key] = copy.deepcopy(value)
        except Exception as exc:
            bad_path = _find_uncopyable_path(value, f"information[{key!r}]")
            logger.error(
                "deepcopy failed on key=%r (type=%s): %s | path=%s",
                key,
                type(value).__name__,
                exc,
                bad_path,
            )
            # Keep original reference so logging/debugging can continue
            copied[key] = value
    return copied

class YouTubeVideoPostProcessor(postprocessor.common.PostProcessor):
    def __init__(self):
        super(YouTubeVideoPostProcessor, self).__init__(None)

    def run(self, information):
        youtube_dlp_logger = Loggers.get_logger("youtube_dlp")
        full_path = information['filename']
        successfully_processed = False
        error = None
        if os.path.exists(full_path):
            youtube_dlp_logger.info("###############################################")
            youtube_dlp_logger.info(f"# Starting Post-Processing video {full_path} #")
            youtube_dlp_logger.info("###############################################")
            slash_indices = [index for index, character in enumerate(full_path) if character == "/"]
            number_of_slashes = len(slash_indices)
            podcast_being_processed = YouTubePodcast.objects.all().filter(being_processed=True).first()
            if podcast_being_processed:
                youtube_id = information['id']
                current_file_name = full_path[slash_indices[number_of_slashes - 1] + 1:]
                youtube_dlp_logger.info(f"[youtube_video_post_processor.py run()] {current_file_name=}")
                if information['timestamp'] is not None:
                    youtube_dlp_logger.debug(f"[youtube_video_post_processor.py run()] {information['timestamp']=}")
                    timestamp, cbc_vancouver_news_video = get_timestamp(
                        information, current_file_name,podcast_being_processed
                    )
                    if timestamp:
                        youtube_dlp_logger.info(
                            f"[youtube_video_post_processor.py run()] {podcast_being_processed.information_last_updated=}"
                        )
                        youtube_dlp_logger.info(
                            f"[youtube_video_post_processor.py run()] {timestamp=}"
                        )
                        thumbnail = get_thumbnails(information)

                        youtube_dlp_logger.info(f"[youtube_video_post_processor.py run()] {information['uploader']=}")

                        update_podcast_being_processed(podcast_being_processed, timestamp, information, thumbnail)

                        new_file_name = f"{timestamp.strftime('%Y-%m-%d-%H-%M')}-{current_file_name}"
                        youtube_dlp_logger.info(f"[youtube_video_post_processor.py run()] {new_file_name=}")

                        index_of_last_period = new_file_name.rfind('.')
                        youtube_dlp_logger.info(f"[youtube_video_post_processor.py run()] {index_of_last_period=}")
                        if index_of_last_period != -1:
                            youtube_dlp_logger.info(
                                f"[youtube_video_post_processor.py run()] {new_file_name[index_of_last_period:]=}"
                            )

                            if podcast_being_processed.cbc_news:
                                new_file_name = (
                                    f"{new_file_name[:index_of_last_period]}_{youtube_id}"
                                    f"{new_file_name[index_of_last_period:]}"
                                )
                                youtube_dlp_logger.info(
                                    f"[youtube_video_post_processor.py run()] new_file_name for cbc_news={new_file_name}"
                                )

                        new_file_name = string_cleaner(new_file_name)
                        youtube_dlp_logger.info(f"[youtube_video_post_processor.py run()] cleaned {new_file_name=}")
                        old_file_path = f"{full_path[:slash_indices[number_of_slashes - 1] + 1]}{current_file_name}"
                        youtube_dlp_logger.info(f"[youtube_video_post_processor.py run()] {old_file_path=}")
                        new_file_path = f"{full_path[:slash_indices[number_of_slashes - 1] + 1]}{new_file_name}"

                        youtube_dlp_logger.info(f"[youtube_video_post_processor.py run()] {new_file_path=}")

                        os.rename(old_file_path, new_file_path)
                        release_stamp = int(timestamp.strftime('%Y-%m-%d-%H-%M').replace("-", ""))
                        youtube_dlp_logger.info(f"[youtube_video_post_processor.py run()] {release_stamp=}")
                        grouping_release_stamp = int(timestamp.strftime('%Y-%m-%d').replace("-", ""))
                        youtube_dlp_logger.info(f"[youtube_video_post_processor.py run()] {grouping_release_stamp=}")

                        original_title = information.get('title', None)
                        description = information.get('description', None)
                        original_url = information.get('original_url', None)
                        filesize = information.get('filesize', None)
                        filesize_approx = information.get('filesize_approx', None)
                        duration = information.get('duration', None)

                        youtube_dlp_logger.info(f"[youtube_video_post_processor.py run()] {original_title=}")
                        youtube_dlp_logger.info(f"[youtube_video_post_processor.py run()] {description=}")
                        youtube_dlp_logger.info(f"[youtube_video_post_processor.py run()] podcast={podcast_being_processed}")
                        youtube_dlp_logger.info(f"[youtube_video_post_processor.py run()] {original_url=}")
                        youtube_dlp_logger.info(f"[youtube_video_post_processor.py run()] {thumbnail=}")
                        youtube_dlp_logger.info(f"[youtube_video_post_processor.py run()] {filesize=}")
                        youtube_dlp_logger.info(f"[youtube_video_post_processor.py run()] {filesize_approx=}")
                        youtube_dlp_logger.info(f"[youtube_video_post_processor.py run()] {duration=}")
                        if filesize:
                            file_size = filesize
                        elif filesize_approx:
                            file_size = filesize_approx
                        else:
                            youtube_dlp_logger.warn(
                                f"could not find the file size for {original_title} with a url of {original_url}"
                            )
                            file_size = os.path.getsize(new_file_path) #temporary until bug gets fixed
                        youtube_podcast_video = YouTubeVideo.objects.all().filter(
                            video_id=youtube_id).first()
                        if not youtube_podcast_video:
                            youtube_podcast_video = YouTubeVideo()
                        youtube_podcast_video.file_not_found = False
                        youtube_podcast_video.video_id = youtube_id
                        youtube_podcast_video.filename = new_file_name
                        youtube_podcast_video.original_title = original_title
                        youtube_podcast_video.description = description
                        youtube_podcast_video.podcast = podcast_being_processed
                        youtube_podcast_video.date = timestamp
                        youtube_podcast_video.identifier_number = release_stamp
                        youtube_podcast_video.grouping_number = grouping_release_stamp
                        youtube_podcast_video.url = original_url
                        youtube_podcast_video.image = thumbnail
                        youtube_podcast_video.size = file_size
                        youtube_podcast_video.extension = new_file_name[index_of_last_period:]
                        youtube_podcast_video.duration = duration
                        youtube_podcast_video.published = podcast_being_processed.automatically_publish
                        youtube_podcast_video.save()
                        youtube_dlp_logger.info(f"[youtube_video_post_processor.py run()] {youtube_podcast_video} saved")
                        if cbc_vancouver_news_video:
                            youtube_podcast_video_grouping = PodcastVideoGrouping(
                                grouping_number=grouping_release_stamp, podcast=podcast_being_processed,
                                podcast_video=youtube_podcast_video
                            )
                            youtube_podcast_video_grouping.save()
                            youtube_dlp_logger.info(
                                f"[youtube_video_post_processor.py run()] {youtube_podcast_video_grouping} saved")
                        successfully_processed = True
                    else:
                        error = "unable to get a timestamp"
                        os.remove(full_path)
                else:
                    info_copy = _safe_deepcopy_dict(information, youtube_dlp_logger)
                    info_copy["formats"] = None
                    info_copy["subtitles"] = None
                    info_copy["automatic_captions"] = None
                    info_copy["thumbnails"] = None
                    info_copy['chapters'] = None
                    youtube_dlp_logger.error(
                        "info_copy is %s",
                        json.dumps(info_copy, indent=4, default=_json_default),
                    )
                    error = f"{info_copy['timestamp']=}"
                    os.remove(full_path)
            else:
                error = "no podcast being processed"
                os.remove(full_path)
        else:
            error = f"{full_path} does not exist"
        if successfully_processed:
            youtube_dlp_logger.info("###############################################")
            youtube_dlp_logger.info(f"# Finished Post-Processing video {full_path} #")
            youtube_dlp_logger.info("###############################################")
        else:
            youtube_dlp_logger.error("##############################################")
            youtube_dlp_logger.error(f"# Unable to Post-Process video {full_path}  #")
            youtube_dlp_logger.error(f"# {error=} #")
            youtube_dlp_logger.error("##############################################")
        return [], information
