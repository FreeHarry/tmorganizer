<?xml version="1.0" encoding="utf-8"?>
<!-- *********************************************************************** -->
<!-- XSL template for TMOrganizer -->
<!-- Usage: Live and Ministry Meeting printout -->
<!-- Author: Hanöfner Harald -->
<!-- *********************************************************************** -->

<xsl:stylesheet version="1.0"
    xmlns:tmo="http://4hy.de/tmorganizer/printing"
    xmlns:xsl="http://www.w3.org/1999/XSL/Transform"
    xmlns:fo="http://www.w3.org/1999/XSL/Format"
    xmlns:str="http://exslt.org/strings"
    xmlns:dates="http://exslt.org/dates-and-times"
    xmlns:xalan="http://xml.apache.org/xalan"
    xmlns:javastr="xalan:java/java.lang.String">

  <xsl:import href="lmm-styles.xsl"/>
  <xsl:output method="xml" indent="yes"/>

  <!-- get language from given parameter and load messages file -->
  <!-- Using example: "$messages/Name/tmsg[@lang=$lang]" -->
  <xsl:param name="lang" />
  <xsl:variable name="messages" select="document('messages.xml')/messages"/>

  <!-- load study names -->
  <!-- Using example: "$studies/study[$studynumber]" -->
  <xsl:variable name="studies" select="$messages/StudyNames/tmsg[@lang=$lang]"/>

  <!-- set the study description mode (0=short, 1=long) -->
  <xsl:variable name="study_description_mode" select="'1'"/>

  <!-- set the mode for filling empty name fields with the chairman's name -->
  <!-- 0=No filling, 1=fill only at first prayer, 2=fill always -->
  <xsl:variable name="fill_with_chairman_mode" select="'1'"/>

  <xsl:template match="/">
    <fo:root>

      <!-- defines the layout master -->
      <fo:layout-master-set>
        <fo:simple-page-master master-name="MasterPage"
              page-height="29.7cm" page-width="21.0cm" margin="0.8cm">
          <fo:region-body margin-top="1.5cm" margin-bottom="0.8cm"/>
          <fo:region-before extent="1.5cm"/>
          <fo:region-after extent="0.8cm" display-align="after"/>
        </fo:simple-page-master>
      </fo:layout-master-set>

      <!-- starts actual layout -->
      <fo:page-sequence master-reference="MasterPage">

        <!-- page header -->
        <fo:static-content flow-name="xsl-region-before">
          <fo:block border-bottom="2.0pt solid #575A5D" padding-bottom="1pt">
            <fo:table xsl:use-attribute-sets="table" border-bottom="0.7pt solid #575A5D">
              <fo:table-column column-width="34%"/>
              <fo:table-column column-width="66%"/>
              <fo:table-body>
                <fo:table-row>

                  <fo:table-cell xsl:use-attribute-sets="td" padding-bottom="0pt" display-align="after">
                    <fo:block xsl:use-attribute-sets="h2">
                      <fo:inline><xsl:value-of select="/tmo:tmodata/tmo:project/tmo:p_congregation"/></fo:inline>
                    </fo:block>
                  </fo:table-cell>

                  <fo:table-cell xsl:use-attribute-sets="td" padding-bottom="0pt" display-align="after">
                    <fo:block xsl:use-attribute-sets="h1" text-align="right">
                      <xsl:value-of select="$messages/MidWeekMeeting/tmsg[@lang=$lang]"/>
                    </fo:block>
                  </fo:table-cell>

                </fo:table-row>
              </fo:table-body>
            </fo:table>
          </fo:block>
        </fo:static-content>

        <!-- page footer -->
        <fo:static-content flow-name="xsl-region-after">
          <fo:block xsl:use-attribute-sets="body" color="#575A5D" font-weight="bold" border-top="2.0pt solid #575A5D" padding-top="1pt">
            <fo:table xsl:use-attribute-sets="table" border-top="0.7pt solid #575A5D">
              <fo:table-column column-width="66%"/>
              <fo:table-column column-width="34%"/>
              <fo:table-body>
                <fo:table-row>

                  <fo:table-cell xsl:use-attribute-sets="td">
                    <fo:block>
                      <fo:inline><xsl:value-of select="str:split(/tmo:tmodata/tmo:project/tmo:p_cdt_iso, 'T')[1]"/></fo:inline>
                      <xsl:if test="/tmo:tmodata/tmo:project/tmo:p_cuser!=''">
                        <fo:inline>,&#160;<xsl:value-of select="/tmo:tmodata/tmo:project/tmo:p_cuser"/>
                        </fo:inline>
                      </xsl:if>
                    </fo:block>
                  </fo:table-cell>

                  <fo:table-cell xsl:use-attribute-sets="td" border-left="2.0pt solid #575A5D">
                    <fo:block text-align="center">
                      <fo:inline>TMOrganizer</fo:inline>
                    </fo:block>
                  </fo:table-cell>

                </fo:table-row>
              </fo:table-body>
            </fo:table>
          </fo:block>
        </fo:static-content>

        <!-- page body -->
        <fo:flow flow-name="xsl-region-body">

          <!-- check nodes and raise an error message if there are none -->
          <xsl:variable name="mnodes" select="/tmo:tmodata/tmo:meetings/tmo:node[tmo:n_mtyp='1']"/>
          <xsl:if test="count($mnodes)=0">
            <fo:block xsl:use-attribute-sets="h1" color="red" text-align="center">
              <xsl:value-of select="$messages/NoValidData/tmsg[@lang=$lang]"/>
            </fo:block>
          </xsl:if>

          <!-- iterate through meeting nodes -->
          <xsl:for-each select="$mnodes">

            <fo:block-container xsl:use-attribute-sets="body" page-break-inside="avoid" space-after.minimum="1.0cm">

              <fo:table xsl:use-attribute-sets="table">
                <fo:table-column column-width="60%"/>
                <fo:table-column column-width="20%"/>
                <fo:table-column column-width="20%"/>
                <fo:table-body>

                  <!-- build meeting header -->
                  <fo:table-row>

                    <fo:table-cell xsl:use-attribute-sets="td">
                      <fo:block xsl:use-attribute-sets="h2">
                        <fo:inline><xsl:call-template name="DateStr"/>&#160;&#160;|&#160;&#160;</fo:inline>
                        <fo:inline><xsl:value-of select="tmo:n_scheme"/></fo:inline>
                      </fo:block>
                    </fo:table-cell>

                    <xsl:if test="@selected='1'">
                      <fo:table-cell xsl:use-attribute-sets="td">
                        <fo:block font-weight="bold" font-size="8pt" color="#575A5D" text-align="right">
                          <xsl:value-of select="$messages/Chairman/tmsg[@lang=$lang]"/>:
                        </fo:block>
                      </fo:table-cell>

                      <fo:table-cell xsl:use-attribute-sets="td">
                        <fo:block>
                          <xsl:value-of select="tmo:n_name_trimmed"/>
                        </fo:block>
                      </fo:table-cell>
                    </xsl:if>

                  </fo:table-row>
                  <fo:table-row>

                    <fo:table-cell xsl:use-attribute-sets="td" font-weight="bold" color="red" linefeed-treatment="preserve">
                      <fo:block>
                        <xsl:value-of select="tmo:n_mblock"/>
                      </fo:block>
                    </fo:table-cell>

                    <xsl:if test="@selected='1'">
                      <fo:table-cell xsl:use-attribute-sets="td">
                        <fo:block font-weight="bold" font-size="8pt" color="#575A5D" text-align="right">
                          <xsl:value-of select="$messages/Counselor2/tmsg[@lang=$lang]"/>:
                        </fo:block>
                      </fo:table-cell>

                      <fo:table-cell xsl:use-attribute-sets="td">
                        <fo:block>
                          <xsl:value-of select="tmo:n_assistants_trimmed"/>
                        </fo:block>
                      </fo:table-cell>
                    </xsl:if>

                  </fo:table-row>
                </fo:table-body>
              </fo:table>

              <!-- block: song, prayer and opening comments -->
              <fo:block-container page-break-inside="avoid" height="3cm">

                <fo:table xsl:use-attribute-sets="table">
                <fo:table-column column-width="5%"/>
                <fo:table-column column-width="55%"/>
                <fo:table-column column-width="20%"/>
                <fo:table-column column-width="20%"/>

                  <fo:table-body>
                    <!-- iterate through the first two subnodes -->
                    <xsl:for-each select="./tmo:node[@typ='JNode' and (tmo:n_index='0' or tmo:n_index='1')]">
                      <xsl:call-template name="JNode">
                      </xsl:call-template>
                    </xsl:for-each>
                  </fo:table-body>

                </fo:table>
              </fo:block-container>

              <!-- block: TREASURES FROM GOD’S WORD -->
              <fo:block-container page-break-inside="avoid" height="6.9cm">

                <fo:table xsl:use-attribute-sets="table">
                  <fo:table-column column-width="5%"/>
                  <fo:table-column column-width="55%"/>
                  <fo:table-column column-width="20%"/>
                  <fo:table-column column-width="20%"/>

                  <fo:table-body>
                    <!-- iterate through the first folder-subnode -->
                    <xsl:for-each select="./tmo:node[@typ='FNode' and tmo:n_index='2']">
                      <xsl:call-template name="FNode">
                      </xsl:call-template>
                    </xsl:for-each>
                  </fo:table-body>

                </fo:table>
              </fo:block-container>

              <!-- block: APPLY YOURSELF TO THE FIELD MINISTRY -->
              <fo:block-container page-break-inside="avoid" height="6.9cm">

                <fo:table xsl:use-attribute-sets="table">
                  <fo:table-column column-width="5%"/>
                  <fo:table-column column-width="55%"/>
                  <fo:table-column column-width="20%"/>
                  <fo:table-column column-width="20%"/>

                  <fo:table-body>
                    <!-- iterate through the second folder-subnode -->
                    <xsl:for-each select="./tmo:node[@typ='FNode' and tmo:n_index='3']">
                      <xsl:call-template name="FNode">
                      </xsl:call-template>
                    </xsl:for-each>
                  </fo:table-body>

                </fo:table>
              </fo:block-container>

              <!-- block: LIVING AS CHRISTIANS -->
              <fo:block-container page-break-inside="avoid" height="6.9cm">

                <fo:table xsl:use-attribute-sets="table">
                  <fo:table-column column-width="5%"/>
                  <fo:table-column column-width="55%"/>
                  <fo:table-column column-width="20%"/>
                  <fo:table-column column-width="20%"/>

                  <fo:table-body>
                    <!-- iterate through the third folder-subnode -->
                    <xsl:for-each select="./tmo:node[@typ='FNode' and tmo:n_index='4']">
                      <xsl:call-template name="FNode">
                      </xsl:call-template>
                    </xsl:for-each>
                    <!-- iterate through the last job-subnodes -->
                    <xsl:for-each select="./tmo:node[@typ='JNode' and (tmo:n_index='5' or tmo:n_index='6')]">
                      <xsl:call-template name="JNode">
                      </xsl:call-template>
                    </xsl:for-each>
                  </fo:table-body>

                </fo:table>
              </fo:block-container>

            </fo:block-container>

          </xsl:for-each>
          <fo:block id="SV_RefID_PageTotal"/>
        </fo:flow>
      </fo:page-sequence>
    </fo:root>
  </xsl:template>

  <!-- ******************** -->
  <!-- form FNode table row -->
  <xsl:template name="FNode">

    <!-- an empty row as empty space distance -->
    <fo:table-row>
      <fo:table-cell xsl:use-attribute-sets="td" number-columns-spanned="4" padding="3pt">
        <fo:block></fo:block>
      </fo:table-cell>
    </fo:table-row>

    <!-- category of meeting part (colored) -->
    <fo:table-row>

      <fo:table-cell xsl:use-attribute-sets="td" number-columns-spanned="2">
        <!-- detect background color -->
        <xsl:if test="tmo:n_index='2'">
          <xsl:attribute name="background-color">#575A5D</xsl:attribute>
        </xsl:if>
        <xsl:if test="tmo:n_index='3'">
          <xsl:attribute name="background-color">#BE8900</xsl:attribute>
        </xsl:if>
        <xsl:if test="tmo:n_index='4'">
          <xsl:attribute name="background-color">#7E0024</xsl:attribute>
        </xsl:if>
        <fo:block xsl:use-attribute-sets="h3" color="white">
          <fo:inline>
            &#160;<xsl:value-of select="tmo:n_title"/>
          </fo:inline>
        </fo:block>
      </fo:table-cell>

      <fo:table-cell xsl:use-attribute-sets="td">
        <fo:block font-weight="bold" font-size="8pt" color="#575A5D">
          <xsl:if test="tmo:n_index='2'">
            <xsl:value-of select="$messages/Room2/tmsg[@lang=$lang]"/>
          </xsl:if>
        </fo:block>
      </fo:table-cell>

      <fo:table-cell xsl:use-attribute-sets="td">
        <fo:block font-weight="bold" font-size="8pt" color="#575A5D">
          <xsl:if test="tmo:n_index='2'">
            <xsl:value-of select="$messages/Room1/tmsg[@lang=$lang]"/>
          </xsl:if>
        </fo:block>
      </fo:table-cell>

    </fo:table-row>

    <!-- an empty row as empty space distance -->
    <fo:table-row>
      <fo:table-cell xsl:use-attribute-sets="td" number-columns-spanned="4" padding="1pt">
        <fo:block></fo:block>
      </fo:table-cell>
    </fo:table-row>

    <!-- iterate through all job children nodes -->
    <xsl:for-each select="./tmo:node[@typ='JNode']">
      <xsl:call-template name="JNode">
      </xsl:call-template>
    </xsl:for-each>

  </xsl:template>

  <!-- ******************** -->
  <!-- form JNode table row -->
  <xsl:template name="JNode">

    <!-- an empty row as empty space distance -->
    <xsl:if test="tmo:n_index='0'">
      <fo:table-row>
        <fo:table-cell xsl:use-attribute-sets="td" number-columns-spanned="4" padding="3pt">
          <fo:block></fo:block>
        </fo:table-cell>
      </fo:table-row>
    </xsl:if>

    <!-- time, title, names in room2, names in room1 -->
    <xsl:if test="@selected='1'">
      <fo:table-row>

        <fo:table-cell xsl:use-attribute-sets="td" display-align="before">
          <fo:block color="#575A5D" font-weight="bold" font-size="9pt" padding-top="1pt">
            <xsl:value-of select="substring(tmo:n_time_str,1,5)"/>
          </fo:block>
        </fo:table-cell>

        <fo:table-cell xsl:use-attribute-sets="td" display-align="before">
          <fo:block>
            <fo:list-block provisional-distance-between-starts="7pt" end-indent="7pt">
              <fo:list-item>
                <fo:list-item-label>
                  <fo:block>
                    <fo:inline font-family="FreeMono">&#x2022;</fo:inline>
                  </fo:block>
                </fo:list-item-label>
                <fo:list-item-body start-indent="body-start()">
                  <fo:block>
                    <fo:inline>
                      <xsl:value-of select="tmo:n_title"/>
                    </fo:inline>
                    <xsl:if test="tmo:n_length_str!=''">
                      <fo:inline font-size="9pt">
                        (<xsl:value-of select="tmo:n_length_str"/>)
                      </fo:inline>
                    </xsl:if>
                  </fo:block>
                  <xsl:if test="tmo:n_scheme!=''">
                    <fo:block color="#303030" font-size="9.5pt" line-height="80%" linefeed-treatment="preserve">
                      <fo:inline>
                        <xsl:value-of select="tmo:n_scheme"/>
                      </fo:inline>
                    </fo:block>
                  </xsl:if>
                 </fo:list-item-body>
              </fo:list-item>
            </fo:list-block>
          </fo:block>
        </fo:table-cell>

        <fo:table-cell xsl:use-attribute-sets="td" display-align="before">
          <fo:block-container padding-top="1.7pt">
            <xsl:choose>
              <xsl:when test="tmo:n_index='0' or (tmo:n_index!='1' and ../@typ='MNode' and position()=last())">
                <fo:block font-weight="bold" font-size="8pt" color="#575A5D" text-align="right">
                  <xsl:value-of select="$messages/Prayer/tmsg[@lang=$lang]"/>:
                </fo:block>
              </xsl:when>
              <xsl:when test="../tmo:n_index='4' and position()=last() and count(../../tmo:node[*])=7">
                <fo:block font-weight="bold" font-size="8pt" color="#575A5D" text-align="right">
                  <xsl:value-of select="$messages/Conductor/tmsg[@lang=$lang]"/>&#47;<xsl:value-of select="$messages/Reader/tmsg[@lang=$lang]"/>:
                </fo:block>
              </xsl:when>
              <xsl:otherwise>
                <fo:block line-height="90%">
                  <!-- add SHORT study string if study description mode is 0 -->
                  <xsl:if test="$study_description_mode='0' and tmo:node[1]/tmo:n_study!='0'">
                    <fo:inline color="#7E0024" font-size="7pt" font-weight="bold" padding="0.7pt" padding-bottom="0pt" border="1pt solid #7E0024" vertical-align="middle">
                      <xsl:value-of select="$messages/StudyShort/tmsg[@lang=$lang]"/><xsl:value-of select="tmo:node[1]/tmo:n_study"/></fo:inline>
                      <fo:inline>&#160;</fo:inline>
                  </xsl:if>
                  <!-- add LONG study string if study description mode is 1 -->
                  <xsl:if test="$study_description_mode='1' and tmo:node[1]/tmo:n_study!='0'">
                    <fo:block-container overflow="hidden" padding="0.7pt" margin-bottom="0.7pt" border="0.7pt solid #7E0024">
                      <fo:block line-height="90%" color="#7E0024" font-size="7pt" font-weight="bold" >
                        <xsl:variable name="studynumber" select="number(tmo:node[1]/tmo:n_study)"/>
                        <xsl:value-of select="$messages/StudyShort/tmsg[@lang=$lang]"/><xsl:value-of select="$studynumber"/>&#160;<xsl:value-of select="$studies/study[$studynumber]"/>
                      </fo:block>
                    </fo:block-container>
                  </xsl:if>
                  <!-- detect name -->
                  <xsl:value-of select="tmo:node[1]/tmo:n_name_trimmed"/>
                  <xsl:if test="tmo:node[1]/tmo:n_assistants_trimmed!=''">
                    <fo:inline>&#47;<xsl:value-of select="tmo:node[1]/tmo:n_assistants_trimmed"/>
                    </fo:inline>
                  </xsl:if>
                </fo:block>
              </xsl:otherwise>
            </xsl:choose>
          </fo:block-container>
        </fo:table-cell>

        <fo:table-cell xsl:use-attribute-sets="td" display-align="before">
          <fo:block-container padding-top="1.7pt">
            <fo:block line-height="90%">
              <!-- add SHORT study string if study description mode is 0 -->
              <xsl:if test="$study_description_mode='0' and tmo:n_study!='0'">
                <fo:inline color="#7E0024" font-size="7pt" font-weight="bold" padding="0.7pt" padding-bottom="0pt" border="1pt solid #7E0024" vertical-align="middle">
                  <xsl:value-of select="$messages/StudyShort/tmsg[@lang=$lang]"/><xsl:value-of select="tmo:n_study"/></fo:inline>
                  <fo:inline>&#160;</fo:inline>
              </xsl:if>
              <!-- add LONG study string if study description mode is 1 -->
              <xsl:if test="$study_description_mode='1' and tmo:n_study!='0'">
                <fo:block-container overflow="hidden" padding="0.7pt" margin-bottom="0.7pt" border="0.7pt solid #7E0024">
                  <fo:block line-height="90%" color="#7E0024" font-size="7pt" font-weight="bold">
                    <xsl:variable name="studynumber" select="number(tmo:n_study)"/>
                    <xsl:value-of select="$messages/StudyShort/tmsg[@lang=$lang]"/><xsl:value-of select="$studynumber"/>&#160;<xsl:value-of select="$studies/study[$studynumber]"/>
                  </fo:block>
                </fo:block-container>
              </xsl:if>
              <!-- detect name; if empty fill it with the name of the chairman -->
              <xsl:if test="tmo:n_name_trimmed!=''">
                <fo:inline>
                  <xsl:value-of select="tmo:n_name_trimmed"/>
                </fo:inline>
              </xsl:if>
              <xsl:if test="($fill_with_chairman_mode='1' and tmo:n_index='0' or $fill_with_chairman_mode='2') and tmo:n_name_trimmed=''">
                <fo:inline>
                  <xsl:value-of select="ancestor::tmo:node[@typ='MNode']/tmo:n_name_trimmed"/>
                </fo:inline>
              </xsl:if>
              <xsl:if test="tmo:n_assistants_trimmed!=''">
                <fo:inline>&#47;<xsl:value-of select="tmo:n_assistants_trimmed"/>
                </fo:inline>
              </xsl:if>
            </fo:block>
          </fo:block-container>
        </fo:table-cell>

      </fo:table-row>
    </xsl:if>

    <!-- an empty compensation row if the current node wasn't selected -->
    <xsl:if test="tmo:n_index!='0'">
      <fo:table-row>
        <fo:table-cell xsl:use-attribute-sets="td" display-align="before" number-columns-spanned="4">
          <fo:block></fo:block>
        </fo:table-cell>
      </fo:table-row>
    </xsl:if>

  </xsl:template>

  <!-- ************************** -->
  <!-- form local datetime string -->
  <xsl:template name="DateStr">

    <!-- build variables -->
    <xsl:variable name="daynames" select="str:split($messages/Weekdays_short/tmsg[@lang=$lang], ',')"/>
    <xsl:variable name="monthnames" select="str:split($messages/MonthsNames/tmsg[@lang=$lang], ',')"/>
    <xsl:variable name="wdaynum" select="number(tmo:n_mweekdaynum)+1"/>
    <xsl:variable name="dttuple" select="str:tokenize(tmo:n_mdt_iso, '-T:')"/>

    <xsl:variable name="wday" select="$daynames[$wdaynum]"/>
    <xsl:variable name="day" select="number($dttuple[3])"/>
    <xsl:variable name="month" select="$monthnames[number($dttuple[2])]"/>
    <xsl:variable name="year" select="number($dttuple[1])"/>

    <!-- form date string -->
    <xsl:variable name="outdt" select="$messages/DateFormat/tmsg[@lang=$lang]"/>
    <xsl:variable name="outdt" select="javastr:replaceAll(string($outdt), '\$B', string($wday))"/>
    <xsl:variable name="outdt" select="javastr:replaceAll(string($outdt), '\$D', string($day))"/>
    <xsl:variable name="outdt" select="javastr:replaceAll(string($outdt), '\$M', string($month))"/>
    <xsl:variable name="outdt" select="javastr:replaceAll(string($outdt), '\$Y', string($year))"/>
    <xsl:value-of select="$outdt"/>

  </xsl:template>

</xsl:stylesheet>
